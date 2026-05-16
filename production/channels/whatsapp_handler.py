"""
WhatsApp Channel Handler (via Twilio)
- Receives inbound webhooks from Twilio
- Sends outbound WhatsApp messages
"""
from __future__ import annotations

import structlog
from typing import Any, Dict, Optional
from tenacity import retry, stop_after_attempt, wait_exponential

logger = structlog.get_logger(__name__)


def _get_twilio_client():
    """Build Twilio client from settings."""
    try:
        from twilio.rest import Client
        from production.config import get_settings
        s = get_settings()
        if not s.twilio_account_sid or not s.twilio_auth_token:
            logger.warning("twilio_credentials_missing")
            return None
        return Client(s.twilio_account_sid, s.twilio_auth_token)
    except ImportError:
        logger.warning("twilio_not_installed")
        return None
    except Exception as exc:
        logger.error("twilio_client_build_failed", error=str(exc))
        return None


class WhatsAppHandler:
    """Handle inbound and outbound WhatsApp messages via Twilio."""

    def __init__(self):
        self._client = None

    def _get_client(self):
        if self._client is None:
            self._client = _get_twilio_client()
        return self._client

    def parse_webhook(self, form_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parse a Twilio inbound webhook POST body into a raw message dict
        that MessageNormalizer understands.
        """
        from_number = form_data.get("From", "").replace("whatsapp:", "").strip()
        body = form_data.get("Body", "").strip()
        profile_name = form_data.get("ProfileName", "")
        sid = form_data.get("MessageSid", "")

        return {
            "from_phone": from_number,
            "body": body,
            "profile_name": profile_name or None,
            "sid": sid,
            "timestamp": None,  # will be filled by normalizer with NOW()
        }

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def send_message(self, to_phone: str, message: str) -> bool:
        """
        Send a WhatsApp message via Twilio.
        to_phone should be in E.164 format: +12345678901
        """
        import asyncio
        from production.config import get_settings

        settings = get_settings()
        client = self._get_client()
        if not client:
            logger.error("whatsapp_send_failed_no_client")
            return False

        to_wa = f"whatsapp:{to_phone}" if not to_phone.startswith("whatsapp:") else to_phone
        loop = asyncio.get_event_loop()

        try:
            await loop.run_in_executor(
                None,
                lambda: client.messages.create(
                    from_=settings.twilio_whatsapp_from,
                    to=to_wa,
                    body=message,
                ),
            )
            logger.info("whatsapp_message_sent", to=to_phone)
            return True
        except Exception as exc:
            logger.error("whatsapp_send_error", error=str(exc), to=to_phone)
            raise
