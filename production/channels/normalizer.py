"""
Message Normalizer - converts channel-specific raw messages into a
unified internal format consumed by the agent worker.
"""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional


class Channel(str, Enum):
    EMAIL = "email"
    WHATSAPP = "whatsapp"
    WEB_FORM = "web_form"
    SLACK = "slack"
    TEAMS = "teams"
    SMS = "sms"


class NormalizedMessage:
    """Unified message representation across all channels."""

    def __init__(
        self,
        channel: Channel,
        customer_identifier: str,       # email or phone (E.164)
        content: str,
        timestamp: datetime,
        customer_name: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        self.channel = channel
        self.customer_identifier = customer_identifier.strip()
        self.content = content.strip()
        self.timestamp = timestamp
        self.customer_name = customer_name
        self.metadata = metadata or {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "channel": self.channel.value,
            "customer_identifier": self.customer_identifier,
            "content": self.content,
            "timestamp": self.timestamp.isoformat(),
            "customer_name": self.customer_name,
            "metadata": self.metadata,
        }


class MessageNormalizer:
    """Normalize raw incoming messages from any channel into NormalizedMessage."""

    def normalize(self, raw_message: Dict[str, Any], channel: Channel) -> NormalizedMessage:
        if channel == Channel.EMAIL:
            return self._normalize_email(raw_message)
        elif channel == Channel.WHATSAPP:
            return self._normalize_whatsapp(raw_message)
        elif channel == Channel.WEB_FORM:
            return self._normalize_webform(raw_message)
        elif channel == Channel.SLACK:
            return self._normalize_slack(raw_message)
        elif channel == Channel.TEAMS:
            return self._normalize_teams(raw_message)
        elif channel == Channel.SMS:
            return self._normalize_sms(raw_message)
        else:
            raise ValueError(f"Unknown channel: {channel}")

    # ── Email ──────────────────────────────────────────────────────────────
    def _normalize_email(self, msg: Dict[str, Any]) -> NormalizedMessage:
        from_email = msg.get("from_email", "").lower().strip()
        subject = msg.get("subject", "(no subject)")
        body = msg.get("body", "")
        content = f"Subject: {subject}\n\n{body}"

        received_at = msg.get("received_at")
        if received_at:
            ts = datetime.fromisoformat(received_at)
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
        else:
            ts = datetime.now(timezone.utc)

        return NormalizedMessage(
            channel=Channel.EMAIL,
            customer_identifier=from_email,
            content=content,
            timestamp=ts,
            customer_name=msg.get("from_name"),
            metadata={
                "thread_id": msg.get("thread_id"),
                "message_id": msg.get("message_id"),
                "to_email": msg.get("to_email"),
            },
        )

    # ── WhatsApp ───────────────────────────────────────────────────────────
    def _normalize_whatsapp(self, msg: Dict[str, Any]) -> NormalizedMessage:
        from_phone = msg.get("from_phone", "").strip()
        body = msg.get("body", "")

        received_at = msg.get("timestamp")
        if received_at:
            ts = datetime.fromisoformat(received_at)
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
        else:
            ts = datetime.now(timezone.utc)

        return NormalizedMessage(
            channel=Channel.WHATSAPP,
            customer_identifier=from_phone,
            content=body,
            timestamp=ts,
            customer_name=msg.get("profile_name"),
            metadata={
                "message_sid": msg.get("sid"),
                "profile_name": msg.get("profile_name"),
                "whatsapp_id": from_phone,
            },
        )

    # ── Web Form ───────────────────────────────────────────────────────────
    def _normalize_webform(self, msg: Dict[str, Any]) -> NormalizedMessage:
        email = msg.get("email", "").lower().strip()
        category = msg.get("category", "general")
        message_text = msg.get("message", "")
        content = f"Category: {category}\n\n{message_text}"

        return NormalizedMessage(
            channel=Channel.WEB_FORM,
            customer_identifier=email,
            content=content,
            timestamp=datetime.now(timezone.utc),
            customer_name=msg.get("name"),
            metadata={
                "form_id": msg.get("form_id"),
                "priority": msg.get("priority", "medium"),
                "category": category,
            },
        )

    # ── Slack ──────────────────────────────────────────────────────────────
    def _normalize_slack(self, msg: Dict[str, Any]) -> NormalizedMessage:
        customer_id = msg.get("customer_external_id", "slack:unknown")
        text = msg.get("text", "")
        metadata = msg.get("metadata", {})

        return NormalizedMessage(
            channel=Channel.SLACK,
            customer_identifier=customer_id,
            content=text,
            timestamp=datetime.now(timezone.utc),
            customer_name=msg.get("customer_name"),
            metadata=metadata,
        )

    # ── Microsoft Teams ────────────────────────────────────────────────────
    def _normalize_teams(self, msg: Dict[str, Any]) -> NormalizedMessage:
        customer_id = msg.get("customer_external_id", "teams:unknown")
        text = msg.get("text", "")
        metadata = msg.get("metadata", {})

        return NormalizedMessage(
            channel=Channel.TEAMS,
            customer_identifier=customer_id,
            content=text,
            timestamp=datetime.now(timezone.utc),
            customer_name=msg.get("customer_name"),
            metadata=metadata,
        )

    # ── SMS ────────────────────────────────────────────────────────────────
    def _normalize_sms(self, msg: Dict[str, Any]) -> NormalizedMessage:
        phone = msg.get("customer_phone", msg.get("customer_external_id", "sms:unknown"))
        text = msg.get("text", "")
        metadata = msg.get("metadata", {})

        return NormalizedMessage(
            channel=Channel.SMS,
            customer_identifier=phone,
            content=text,
            timestamp=datetime.now(timezone.utc),
            customer_name=None,
            metadata=metadata,
        )
