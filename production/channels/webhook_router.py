"""
Unified webhook router — maps incoming channel events to normalised messages
and publishes them to the Kafka `fte.tickets.incoming` topic.

Used by the FastAPI app to handle all channel webhooks in one place.
"""
from __future__ import annotations

import json
from typing import Any

import structlog

from production.channels.normalizer import MessageNormalizer
from production.channels.slack_handler import parse_slack_event
from production.channels.teams_handler import parse_teams_activity
from production.channels.sms_handler import parse_sms_webhook

log = structlog.get_logger(__name__)
normalizer = MessageNormalizer()


async def route_slack_event(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Parse Slack event, normalise, and return normalised message."""
    raw = parse_slack_event(payload)
    if not raw:
        return None
    normalised = await normalizer.normalise(raw)
    log.info("routed_slack_event", external_id=normalised.get("external_id"))
    return normalised


async def route_teams_activity(activity: dict[str, Any]) -> dict[str, Any] | None:
    """Parse Teams activity, normalise, and return normalised message."""
    raw = parse_teams_activity(activity)
    if not raw:
        return None
    normalised = await normalizer.normalise(raw)
    log.info("routed_teams_activity", external_id=normalised.get("external_id"))
    return normalised


async def route_sms_webhook(form_data: dict[str, str]) -> dict[str, Any] | None:
    """Parse Twilio SMS webhook, normalise, and return normalised message."""
    raw = parse_sms_webhook(form_data)
    if not raw:
        return None
    normalised = await normalizer.normalise(raw)
    log.info("routed_sms_webhook", external_id=normalised.get("external_id"))
    return normalised
