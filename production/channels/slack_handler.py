"""
Slack channel handler — receives events via Slack Events API and sends replies.
Supports both direct messages to the bot and @mentions in channels.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import Any

import httpx
import structlog

from production.config import get_settings

log = structlog.get_logger(__name__)
settings = get_settings()


# ─────────────────────────────────────────────────────────────────────────────
# Signature verification
# ─────────────────────────────────────────────────────────────────────────────

def verify_slack_signature(body: bytes, timestamp: str, signature: str) -> bool:
    """Verify that a webhook request came from Slack."""
    if abs(time.time() - float(timestamp)) > 300:
        return False  # Replay attack protection
    base = f"v0:{timestamp}:{body.decode()}"
    expected = "v0=" + hmac.new(
        settings.slack_signing_secret.encode(),
        base.encode(),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


# ─────────────────────────────────────────────────────────────────────────────
# Inbound: parse Slack Events API payload → normalised dict
# ─────────────────────────────────────────────────────────────────────────────

def parse_slack_event(payload: dict[str, Any]) -> dict[str, Any] | None:
    """
    Parse a Slack Events API payload.
    Returns a normalised message dict or None if the event should be ignored.
    """
    event = payload.get("event", {})
    event_type = event.get("type")

    # Only handle messages; ignore bot messages and edits
    if event_type not in ("message", "app_mention"):
        return None
    if event.get("subtype") or event.get("bot_id"):
        return None

    text: str = event.get("text", "")
    # Strip the @bot mention if present
    if "<@" in text:
        text = text.split(">", 1)[-1].strip()

    user_id: str = event.get("user", "unknown")
    channel: str = event.get("channel", "")
    ts: str = event.get("ts", "")
    team: str = payload.get("team_id", "")

    return {
        "channel": "slack",
        "external_id": f"slack:{team}:{channel}:{ts}",
        "customer_external_id": f"slack:{team}:{user_id}",
        "text": text,
        "raw_payload": payload,
        "metadata": {
            "slack_channel": channel,
            "slack_user": user_id,
            "slack_ts": ts,
            "slack_team": team,
        },
    }


# ─────────────────────────────────────────────────────────────────────────────
# Outbound: send reply via Slack Web API
# ─────────────────────────────────────────────────────────────────────────────

async def send_slack_reply(channel: str, thread_ts: str, text: str) -> bool:
    """
    Post a message to a Slack channel, threaded to the original message.
    Uses chat.postMessage with thread_ts to keep replies in-thread.
    """
    if not settings.slack_bot_token:
        log.warning("slack_reply_skipped", reason="SLACK_BOT_TOKEN not configured")
        return False

    payload = {
        "channel": channel,
        "thread_ts": thread_ts,
        "text": text,
        "unfurl_links": False,
        "unfurl_media": False,
    }

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(
                "https://slack.com/api/chat.postMessage",
                headers={
                    "Authorization": f"Bearer {settings.slack_bot_token}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            data = resp.json()
            if not data.get("ok"):
                log.error("slack_reply_failed", error=data.get("error"), channel=channel)
                return False
            log.info("slack_reply_sent", channel=channel, thread_ts=thread_ts)
            return True
    except Exception as exc:
        log.exception("slack_reply_error", exc=str(exc))
        return False


async def send_slack_dm(user_id: str, text: str) -> bool:
    """Open a DM channel and send a private message to a Slack user."""
    if not settings.slack_bot_token:
        return False

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            # Open a DM conversation
            dm_resp = await client.post(
                "https://slack.com/api/conversations.open",
                headers={"Authorization": f"Bearer {settings.slack_bot_token}"},
                json={"users": user_id},
            )
            dm_data = dm_resp.json()
            if not dm_data.get("ok"):
                log.error("slack_dm_open_failed", error=dm_data.get("error"))
                return False

            dm_channel = dm_data["channel"]["id"]
            return await send_slack_reply(dm_channel, "", text)
    except Exception as exc:
        log.exception("slack_dm_error", exc=str(exc))
        return False
