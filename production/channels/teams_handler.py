"""
Microsoft Teams channel handler.
Uses the Bot Framework REST API to receive activity payloads and send replies.
Auth: OAuth2 client-credentials flow against login.microsoftonline.com.
"""
from __future__ import annotations

import time
from typing import Any

import httpx
import structlog

from production.config import get_settings

log = structlog.get_logger(__name__)
settings = get_settings()

# Simple in-memory token cache
_token_cache: dict[str, Any] = {"token": None, "expires_at": 0}


# ─────────────────────────────────────────────────────────────────────────────
# OAuth2 token management
# ─────────────────────────────────────────────────────────────────────────────

async def _get_bot_token() -> str | None:
    """Obtain (or return cached) Bot Framework access token."""
    now = time.time()
    if _token_cache["token"] and now < _token_cache["expires_at"] - 60:
        return _token_cache["token"]

    if not settings.ms_teams_app_id or not settings.ms_teams_app_password:
        log.warning("teams_token_skip", reason="MS_TEAMS credentials not configured")
        return None

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(
                "https://login.microsoftonline.com/botframework.com/oauth2/v2.0/token",
                data={
                    "grant_type": "client_credentials",
                    "client_id": settings.ms_teams_app_id,
                    "client_secret": settings.ms_teams_app_password,
                    "scope": "https://api.botframework.com/.default",
                },
            )
            resp.raise_for_status()
            data = resp.json()
            _token_cache["token"] = data["access_token"]
            _token_cache["expires_at"] = now + data.get("expires_in", 3600)
            return _token_cache["token"]
    except Exception as exc:
        log.exception("teams_token_error", exc=str(exc))
        return None


# ─────────────────────────────────────────────────────────────────────────────
# Inbound: parse Bot Framework activity → normalised dict
# ─────────────────────────────────────────────────────────────────────────────

def parse_teams_activity(activity: dict[str, Any]) -> dict[str, Any] | None:
    """
    Parse a Bot Framework Activity payload (type=message).
    Returns a normalised message dict or None if not actionable.
    """
    if activity.get("type") != "message":
        return None

    text: str = activity.get("text", "").strip()
    if not text:
        return None

    from_info = activity.get("from", {})
    user_id: str = from_info.get("id", "unknown")
    user_name: str = from_info.get("name", "")
    channel_data = activity.get("channelData", {})
    conversation = activity.get("conversation", {})
    service_url: str = activity.get("serviceUrl", "")

    return {
        "channel": "teams",
        "external_id": f"teams:{activity.get('id', '')}",
        "customer_external_id": f"teams:{user_id}",
        "customer_name": user_name,
        "text": text,
        "raw_payload": activity,
        "metadata": {
            "service_url": service_url,
            "conversation_id": conversation.get("id"),
            "activity_id": activity.get("id"),
            "teams_channel": channel_data.get("channel", {}).get("id"),
            "teams_team": channel_data.get("team", {}).get("id"),
        },
    }


# ─────────────────────────────────────────────────────────────────────────────
# Outbound: reply via Bot Framework
# ─────────────────────────────────────────────────────────────────────────────

async def send_teams_reply(
    service_url: str,
    conversation_id: str,
    activity_id: str,
    text: str,
) -> bool:
    """
    Send a reply to a Teams conversation using Bot Framework REST API.
    """
    token = await _get_bot_token()
    if not token:
        return False

    reply_url = (
        f"{service_url.rstrip('/')}/v3/conversations/{conversation_id}"
        f"/activities/{activity_id}"
    )
    reply_body = {
        "type": "message",
        "text": text,
    }

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(
                reply_url,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
                json=reply_body,
            )
            resp.raise_for_status()
            log.info("teams_reply_sent", conversation_id=conversation_id)
            return True
    except Exception as exc:
        log.exception("teams_reply_error", exc=str(exc))
        return False
