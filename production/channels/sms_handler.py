"""
SMS channel handler via Twilio Programmable SMS.
Handles inbound webhook POSTs and sends outbound SMS replies.
"""
from __future__ import annotations

import hashlib
import hmac
import base64
from urllib.parse import urlencode, urlparse

import httpx
import structlog

from production.config import get_settings

log = structlog.get_logger(__name__)
settings = get_settings()


# ─────────────────────────────────────────────────────────────────────────────
# Twilio signature validation
# ─────────────────────────────────────────────────────────────────────────────

def validate_twilio_signature(
    auth_token: str,
    url: str,
    params: dict[str, str],
    signature: str,
) -> bool:
    """
    Validate that an inbound request came from Twilio.
    https://www.twilio.com/docs/usage/security#validating-signatures
    """
    s = url + "".join(f"{k}{v}" for k, v in sorted(params.items()))
    computed = base64.b64encode(
        hmac.new(auth_token.encode(), s.encode(), hashlib.sha1).digest()
    ).decode()
    return hmac.compare_digest(computed, signature)


# ─────────────────────────────────────────────────────────────────────────────
# Inbound: parse Twilio SMS webhook → normalised dict
# ─────────────────────────────────────────────────────────────────────────────

def parse_sms_webhook(form_data: dict[str, str]) -> dict[str, Any] | None:
    """
    Parse a Twilio SMS webhook POST body.
    Returns a normalised message dict.
    """
    from_number: str = form_data.get("From", "")
    to_number: str = form_data.get("To", "")
    body: str = form_data.get("Body", "").strip()
    msg_sid: str = form_data.get("MessageSid", "")

    if not body:
        return None

    return {
        "channel": "sms",
        "external_id": f"sms:{msg_sid}",
        "customer_external_id": f"sms:{from_number}",
        "customer_phone": from_number,
        "text": body,
        "raw_payload": form_data,
        "metadata": {
            "from_number": from_number,
            "to_number": to_number,
            "message_sid": msg_sid,
            "num_media": int(form_data.get("NumMedia", "0")),
        },
    }


# Make Any available
from typing import Any


# ─────────────────────────────────────────────────────────────────────────────
# Outbound: send SMS reply via Twilio REST
# ─────────────────────────────────────────────────────────────────────────────

async def send_sms_reply(to_number: str, body: str) -> bool:
    """
    Send an SMS to `to_number` using Twilio.
    Body is automatically truncated to 1600 chars (Twilio max).
    """
    if not settings.twilio_account_sid or not settings.twilio_auth_token:
        log.warning("sms_reply_skipped", reason="Twilio credentials not configured")
        return False

    if not settings.twilio_phone_number:
        log.warning("sms_reply_skipped", reason="TWILIO_PHONE_NUMBER not configured")
        return False

    # Truncate to Twilio's 1600 char limit
    body = body[:1597] + "..." if len(body) > 1600 else body

    try:
        # Use httpx for async (TwilioClient is sync — wrap it)
        import asyncio
        loop = asyncio.get_event_loop()

        def _send_sync():
            from twilio.rest import Client as TwilioClient
            client = TwilioClient(settings.twilio_account_sid, settings.twilio_auth_token)
            msg = client.messages.create(
                body=body,
                from_=settings.twilio_phone_number,
                to=to_number,
            )
            return msg.sid

        sid = await loop.run_in_executor(None, _send_sync)
        log.info("sms_sent", to=to_number, sid=sid)
        return True
    except Exception as exc:
        log.exception("sms_send_error", exc=str(exc))
        return False


async def send_sms_via_api(to_number: str, body: str) -> bool:
    """
    Alternative: send SMS using Twilio REST API directly (no SDK needed).
    Useful for environments where the Twilio SDK is not installed.
    """
    if not settings.twilio_account_sid or not settings.twilio_auth_token:
        return False

    url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Messages.json"
    body_truncated = body[:1597] + "..." if len(body) > 1600 else body

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(
                url,
                auth=(settings.twilio_account_sid, settings.twilio_auth_token),
                data={
                    "From": settings.twilio_phone_number,
                    "To": to_number,
                    "Body": body_truncated,
                },
            )
            resp.raise_for_status()
            log.info("sms_sent_via_api", to=to_number, sid=resp.json().get("sid"))
            return True
    except Exception as exc:
        log.exception("sms_api_error", exc=str(exc))
        return False
