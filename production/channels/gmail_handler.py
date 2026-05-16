"""
Gmail Channel Handler
- Polls Gmail inbox for new messages using the Gmail API
- Publishes normalized messages to Kafka
- Sends reply emails via the Gmail API (thread-aware)
"""
from __future__ import annotations

import asyncio
import base64
import email as email_lib
import json
import re
import structlog

from datetime import datetime, timezone
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from pathlib import Path
from typing import Any, Dict, List, Optional

from tenacity import retry, stop_after_attempt, wait_exponential

logger = structlog.get_logger(__name__)


def _build_gmail_service():
    """Build and return an authenticated Gmail API service object."""
    try:
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from google.auth.transport.requests import Request
        from googleapiclient.discovery import build

        from production.config import get_settings
        settings = get_settings()

        SCOPES = [
            "https://www.googleapis.com/auth/gmail.readonly",
            "https://www.googleapis.com/auth/gmail.send",
            "https://www.googleapis.com/auth/gmail.modify",
        ]

        creds = None
        token_path = Path(settings.gmail_token_file)
        creds_path = Path(settings.gmail_credentials_file)

        if token_path.exists():
            creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not creds_path.exists():
                    logger.warning("gmail_credentials_missing", path=str(creds_path))
                    return None
                flow = InstalledAppFlow.from_client_secrets_file(str(creds_path), SCOPES)
                creds = flow.run_local_server(port=0)

            token_path.parent.mkdir(parents=True, exist_ok=True)
            token_path.write_text(creds.to_json())

        return build("gmail", "v1", credentials=creds)
    except Exception as exc:
        logger.error("gmail_service_build_failed", error=str(exc))
        return None


class GmailHandler:
    """Polls Gmail and dispatches messages; sends replies."""

    def __init__(self, kafka_producer=None):
        self._service = None
        self._kafka_producer = kafka_producer
        self._processed_ids: set[str] = set()

    def _get_service(self):
        if self._service is None:
            self._service = _build_gmail_service()
        return self._service

    # ── Polling ────────────────────────────────────────────────────────────

    async def poll_inbox(self) -> List[Dict[str, Any]]:
        """Fetch unread messages from Gmail inbox and return as normalized dicts."""
        from production.channels.normalizer import MessageNormalizer, Channel
        loop = asyncio.get_event_loop()
        service = await loop.run_in_executor(None, self._get_service)
        if not service:
            logger.warning("gmail_service_unavailable")
            return []

        try:
            messages = await loop.run_in_executor(
                None,
                lambda: service.users().messages().list(
                    userId="me", labelIds=["UNREAD", "INBOX"], maxResults=50
                ).execute(),
            )
        except Exception as exc:
            logger.error("gmail_poll_failed", error=str(exc))
            return []

        results = []
        for msg_stub in messages.get("messages", []):
            msg_id = msg_stub["id"]
            if msg_id in self._processed_ids:
                continue

            raw = await loop.run_in_executor(
                None,
                lambda mid=msg_id: service.users().messages().get(
                    userId="me", id=mid, format="full"
                ).execute(),
            )

            raw_msg = self._parse_gmail_message(raw)
            normalizer = MessageNormalizer()
            normalized = normalizer.normalize(raw_msg, Channel.EMAIL)

            # Mark as read
            await loop.run_in_executor(
                None,
                lambda mid=msg_id: service.users().messages().modify(
                    userId="me", id=mid, body={"removeLabelIds": ["UNREAD"]}
                ).execute(),
            )

            self._processed_ids.add(msg_id)
            results.append(normalized.to_dict())

        return results

    def _parse_gmail_message(self, raw: Dict) -> Dict[str, Any]:
        """Extract fields from Gmail API raw message."""
        headers = {h["name"].lower(): h["value"] for h in raw.get("payload", {}).get("headers", [])}
        body = self._extract_body(raw.get("payload", {}))
        from_header = headers.get("from", "")
        from_email = re.search(r"[\w.+-]+@[\w.-]+\.\w+", from_header)
        from_name = re.sub(r"<.*>", "", from_header).strip().strip('"')

        return {
            "from_email": from_email.group(0) if from_email else "",
            "from_name": from_name or None,
            "to_email": headers.get("to", ""),
            "subject": headers.get("subject", "(no subject)"),
            "body": body,
            "received_at": datetime.now(timezone.utc).isoformat(),
            "thread_id": raw.get("threadId"),
            "message_id": raw.get("id"),
        }

    def _extract_body(self, payload: Dict) -> str:
        """Recursively extract plain-text body from Gmail payload."""
        mime_type = payload.get("mimeType", "")
        if mime_type == "text/plain":
            data = payload.get("body", {}).get("data", "")
            return base64.urlsafe_b64decode(data + "==").decode("utf-8", errors="replace")
        for part in payload.get("parts", []):
            result = self._extract_body(part)
            if result:
                return result
        return ""

    # ── Sending ────────────────────────────────────────────────────────────

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def send_reply(
        self,
        to_email: str,
        subject: str,
        body: str,
        thread_id: Optional[str] = None,
    ) -> bool:
        """Send an email reply via Gmail API."""
        loop = asyncio.get_event_loop()
        service = await loop.run_in_executor(None, self._get_service)
        if not service:
            logger.error("gmail_send_failed_no_service")
            return False

        msg = MIMEMultipart("alternative")
        msg["To"] = to_email
        msg["Subject"] = subject if subject.startswith("Re:") else f"Re: {subject}"
        msg.attach(MIMEText(body, "plain"))

        raw_bytes = base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")
        body_payload: Dict[str, Any] = {"raw": raw_bytes}
        if thread_id:
            body_payload["threadId"] = thread_id

        try:
            await loop.run_in_executor(
                None,
                lambda: service.users().messages().send(userId="me", body=body_payload).execute(),
            )
            logger.info("gmail_reply_sent", to=to_email)
            return True
        except Exception as exc:
            logger.error("gmail_send_error", error=str(exc))
            raise


async def gmail_polling_loop(kafka_producer=None, interval_seconds: int = 30):
    """Continuous polling loop - runs as a background task."""
    from production.config import get_settings
    settings = get_settings()
    handler = GmailHandler(kafka_producer=kafka_producer)
    logger.info("gmail_polling_started", interval=interval_seconds)

    while True:
        try:
            messages = await handler.poll_inbox()
            if messages and kafka_producer:
                for msg in messages:
                    await kafka_producer.send_and_wait(
                        settings.kafka_topic_incoming,
                        json.dumps(msg).encode(),
                    )
                    logger.info("gmail_message_published", customer=msg["customer_identifier"])
        except Exception as exc:
            logger.error("gmail_poll_loop_error", error=str(exc))

        await asyncio.sleep(interval_seconds)
