"""
FastAPI Application – Customer Success Digital FTE
Endpoints:
  POST /webhook/whatsapp        – Twilio WhatsApp inbound webhook
  POST /api/web-form            – Web form submission
  GET  /api/ticket/{id}         – Ticket status + response
  GET  /api/metrics             – Live metrics summary
  GET  /health                  – Health check
  GET  /                        – Web form UI (HTML)
"""
from __future__ import annotations

import asyncio
import json
import structlog
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import FastAPI, Form, Request, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, EmailStr, Field

from production.config import get_settings
from production.channels.normalizer import MessageNormalizer, Channel
from production.channels.whatsapp_handler import WhatsAppHandler
from production.channels.slack_handler import verify_slack_signature, parse_slack_event
from production.channels.teams_handler import parse_teams_activity
from production.channels.sms_handler import parse_sms_webhook, validate_twilio_signature
from production.database.queries import get_pool, close_pool, get_ticket

logger = structlog.get_logger(__name__)
settings = get_settings()


# ─── Lifespan ─────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown."""
    logger.info("app_starting")
    # Warm up DB pool
    await get_pool()
    yield
    await close_pool()
    logger.info("app_stopped")


app = FastAPI(
    title="Customer Success Digital FTE",
    description="24/7 AI-powered customer support across Email, WhatsApp, and Web Form",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Kafka producer (lazy init) ────────────────────────────────────────────────

_producer = None


async def get_producer():
    global _producer
    if _producer is None:
        try:
            from aiokafka import AIOKafkaProducer
            _producer = AIOKafkaProducer(bootstrap_servers=settings.kafka_bootstrap_servers)
            await _producer.start()
        except Exception as exc:
            logger.warning("kafka_producer_unavailable", error=str(exc))
            _producer = None
    return _producer


async def publish_to_kafka(message: dict) -> bool:
    """Publish a normalized message to Kafka incoming topic. Falls back to direct processing."""
    producer = await get_producer()
    if producer:
        try:
            await producer.send_and_wait(
                settings.kafka_topic_incoming,
                json.dumps(message).encode(),
            )
            return True
        except Exception as exc:
            logger.error("kafka_publish_failed", error=str(exc))

    # Fallback: process directly (no Kafka)
    try:
        from production.agent.customer_success_agent import process_message
        asyncio.create_task(process_message(message))
    except Exception as exc:
        logger.error("direct_process_failed", error=str(exc))
    return False


# ─── Routes ────────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def web_form_ui():
    """Serve the web form HTML page."""
    from production.api.templates import WEB_FORM_HTML
    return HTMLResponse(content=WEB_FORM_HTML)


@app.get("/health")
async def health_check():
    """Health check endpoint for Kubernetes liveness probe."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.fetchval("SELECT 1")
        db_status = "ok"
    except Exception:
        db_status = "error"

    return {
        "status": "healthy" if db_status == "ok" else "degraded",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database": db_status,
        "version": "1.0.0",
    }


# ─── WhatsApp Webhook ──────────────────────────────────────────────────────────

@app.post("/webhook/whatsapp")
async def whatsapp_webhook(request: Request, background_tasks: BackgroundTasks):
    """
    Twilio inbound WhatsApp webhook.
    Twilio sends form-encoded POST data.
    """
    form_data = dict(await request.form())
    logger.info("whatsapp_webhook_received", from_=form_data.get("From", ""))

    handler = WhatsAppHandler()
    raw_msg = handler.parse_webhook(form_data)

    normalizer = MessageNormalizer()
    normalized = normalizer.normalize(raw_msg, Channel.WHATSAPP)
    message_dict = normalized.to_dict()

    background_tasks.add_task(publish_to_kafka, message_dict)

    # Twilio expects an empty TwiML response (we send async)
    return HTMLResponse(content="<Response></Response>", media_type="text/xml")


# ─── Web Form Submission ───────────────────────────────────────────────────────

class WebFormRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    email: str = Field(..., description="Customer email")
    category: str = Field("general", description="general | technical | billing | feedback")
    message: str = Field(..., min_length=10, max_length=5000)
    priority: str = Field("medium", description="low | medium | high")


@app.post("/api/web-form")
async def submit_web_form(payload: WebFormRequest, background_tasks: BackgroundTasks):
    """Accept web form submission and queue for processing."""
    form_id = str(uuid.uuid4())
    raw_msg = {
        "email": payload.email,
        "name": payload.name,
        "category": payload.category,
        "message": payload.message,
        "priority": payload.priority,
        "form_id": form_id,
    }

    normalizer = MessageNormalizer()
    normalized = normalizer.normalize(raw_msg, Channel.WEB_FORM)
    message_dict = normalized.to_dict()

    background_tasks.add_task(publish_to_kafka, message_dict)

    logger.info("web_form_submitted", email=payload.email, form_id=form_id)

    return {
        "status": "received",
        "form_id": form_id,
        "message": (
            "Thank you! Your message has been received. "
            "Our AI support agent will respond within a few minutes. "
            "You will receive a response via email."
        ),
        "ticket_reference": form_id[:8].upper(),
    }


# ─── Ticket Status ─────────────────────────────────────────────────────────────

@app.get("/api/ticket/{ticket_id}")
async def get_ticket_status(ticket_id: str):
    """Retrieve ticket status and any agent response."""
    ticket = await get_ticket(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    from production.database.queries import get_conversation_messages, get_pool
    pool = await get_pool()

    # Get agent messages for this ticket
    agent_messages = []
    if ticket.get("conversation_id"):
        msgs = await get_conversation_messages(str(ticket["conversation_id"]))
        agent_messages = [
            {
                "role": m["role"],
                "content": m["content"],
                "timestamp": m["created_at"].isoformat() if hasattr(m["created_at"], "isoformat") else str(m["created_at"]),
                "channel": m["channel"],
            }
            for m in msgs
        ]

    return {
        "ticket_id": str(ticket["id"]),
        "status": ticket["status"],
        "category": ticket["category"],
        "priority": ticket["priority"],
        "channel": ticket["source_channel"],
        "created_at": ticket["created_at"].isoformat() if hasattr(ticket["created_at"], "isoformat") else str(ticket["created_at"]),
        "escalated": ticket["status"] == "escalated",
        "escalation_reason": ticket.get("escalation_reason"),
        "messages": agent_messages,
    }


# ─── Metrics Summary ───────────────────────────────────────────────────────────

@app.get("/api/metrics")
async def get_metrics_summary():
    """Return live operational metrics summary."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            summary = await conn.fetchrow("""
                SELECT
                    COUNT(*) AS total_tickets,
                    AVG(processing_latency_ms) AS avg_latency_ms,
                    PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY processing_latency_ms) AS p95_latency_ms,
                    AVG(sentiment_score) AS avg_sentiment,
                    SUM(CASE WHEN escalated THEN 1 ELSE 0 END)::float / NULLIF(COUNT(*), 0) AS escalation_rate,
                    SUM(CASE WHEN success THEN 1 ELSE 0 END)::float / NULLIF(COUNT(*), 0) AS success_rate
                FROM metrics
                WHERE recorded_at > NOW() - INTERVAL '24 hours'
            """)

            by_channel = await conn.fetch("""
                SELECT channel, COUNT(*) AS count, AVG(processing_latency_ms) AS avg_latency_ms
                FROM metrics
                WHERE recorded_at > NOW() - INTERVAL '24 hours'
                GROUP BY channel
            """)

        return {
            "period": "last_24_hours",
            "total_tickets": summary["total_tickets"],
            "avg_latency_ms": round(summary["avg_latency_ms"] or 0, 1),
            "p95_latency_ms": round(summary["p95_latency_ms"] or 0, 1),
            "avg_sentiment": round(summary["avg_sentiment"] or 0, 3),
            "escalation_rate": round((summary["escalation_rate"] or 0) * 100, 1),
            "success_rate": round((summary["success_rate"] or 0) * 100, 1),
            "by_channel": [
                {"channel": r["channel"], "count": r["count"], "avg_latency_ms": round(r["avg_latency_ms"] or 0, 1)}
                for r in by_channel
            ],
            "targets": {
                "p95_latency_ms": 3000,
                "escalation_rate_pct": 20,
                "success_rate_pct": 99,
            },
        }
    except Exception as exc:
        logger.error("metrics_query_error", error=str(exc))
        raise HTTPException(status_code=500, detail="Could not retrieve metrics")


# ─── Gmail polling trigger (manual for testing) ────────────────────────────────

@app.post("/api/gmail/poll")
async def trigger_gmail_poll(background_tasks: BackgroundTasks):
    """Manually trigger Gmail inbox poll (for testing; normally runs on schedule)."""
    async def _poll():
        from production.channels.gmail_handler import GmailHandler
        handler = GmailHandler()
        messages = await handler.poll_inbox()
        for msg in messages:
            await publish_to_kafka(msg)
        logger.info("gmail_poll_triggered", messages_found=len(messages))

    background_tasks.add_task(_poll)
    return {"status": "polling_started"}


# ─── Slack Webhook ─────────────────────────────────────────────────────────────

@app.post("/webhook/slack")
async def slack_webhook(request: Request, background_tasks: BackgroundTasks):
    """
    Slack Events API webhook.
    Handles URL verification challenge and message events.
    Signature verified using SLACK_SIGNING_SECRET.
    """
    body = await request.body()
    payload = await request.json()

    # Handle Slack URL verification (one-time challenge on app setup)
    if payload.get("type") == "url_verification":
        return JSONResponse({"challenge": payload["challenge"]})

    # Verify Slack signature
    timestamp = request.headers.get("X-Slack-Request-Timestamp", "")
    signature = request.headers.get("X-Slack-Signature", "")
    if settings.slack_signing_secret and not verify_slack_signature(body, timestamp, signature):
        raise HTTPException(status_code=403, detail="Invalid Slack signature")

    raw_msg = parse_slack_event(payload)
    if not raw_msg:
        return JSONResponse({"ok": True})  # Ignore non-message events

    normalizer = MessageNormalizer()
    normalized = normalizer.normalize(raw_msg, Channel.SLACK)
    message_dict = normalized.to_dict()

    # Store metadata needed to reply back
    message_dict["slack_metadata"] = raw_msg.get("metadata", {})
    background_tasks.add_task(publish_to_kafka, message_dict)

    logger.info("slack_event_queued", external_id=raw_msg.get("external_id"))
    return JSONResponse({"ok": True})


# ─── Microsoft Teams Webhook ───────────────────────────────────────────────────

@app.post("/webhook/teams")
async def teams_webhook(request: Request, background_tasks: BackgroundTasks):
    """
    Microsoft Teams Bot Framework activity webhook.
    Receives Activity objects from the Bot Framework Service.
    """
    try:
        activity = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    raw_msg = parse_teams_activity(activity)
    if not raw_msg:
        return JSONResponse({"type": "invokeResponse", "value": {"status": 200}})

    normalizer = MessageNormalizer()
    normalized = normalizer.normalize(raw_msg, Channel.TEAMS)
    message_dict = normalized.to_dict()
    message_dict["teams_metadata"] = raw_msg.get("metadata", {})

    background_tasks.add_task(publish_to_kafka, message_dict)

    logger.info("teams_activity_queued", external_id=raw_msg.get("external_id"))
    return JSONResponse({"type": "invokeResponse", "value": {"status": 200}})


# ─── SMS Webhook ───────────────────────────────────────────────────────────────

@app.post("/webhook/sms")
async def sms_webhook(request: Request, background_tasks: BackgroundTasks):
    """
    Twilio SMS inbound webhook.
    Validates Twilio signature then queues the message for processing.
    """
    form_data = dict(await request.form())

    # Validate Twilio signature if auth token is configured
    if settings.twilio_auth_token:
        signature = request.headers.get("X-Twilio-Signature", "")
        url = str(request.url)
        if not validate_twilio_signature(settings.twilio_auth_token, url, form_data, signature):
            raise HTTPException(status_code=403, detail="Invalid Twilio signature")

    raw_msg = parse_sms_webhook(form_data)
    if not raw_msg:
        return HTMLResponse(content="<Response></Response>", media_type="text/xml")

    normalizer = MessageNormalizer()
    normalized = normalizer.normalize(raw_msg, Channel.SMS)
    message_dict = normalized.to_dict()
    message_dict["sms_metadata"] = raw_msg.get("metadata", {})

    background_tasks.add_task(publish_to_kafka, message_dict)

    logger.info("sms_webhook_queued", from_=form_data.get("From", ""))
    return HTMLResponse(content="<Response></Response>", media_type="text/xml")


# ─── Real-time Dashboard ───────────────────────────────────────────────────────

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard():
    """Serve the real-time operations dashboard."""
    from production.api.templates import DASHBOARD_HTML
    return HTMLResponse(content=DASHBOARD_HTML)


@app.get("/api/dashboard/live")
async def dashboard_live():
    """
    Live dashboard data endpoint — polled every 5s by the dashboard UI.
    Returns tickets, channel breakdown, latency, escalation queue, and CSAT.
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Overall stats (last 24h)
            stats = await conn.fetchrow("""
                SELECT
                    COUNT(*) AS total,
                    SUM(CASE WHEN escalated THEN 1 ELSE 0 END) AS escalated,
                    SUM(CASE WHEN success THEN 1 ELSE 0 END) AS resolved,
                    ROUND(AVG(processing_latency_ms)::numeric, 0) AS avg_latency_ms,
                    ROUND(AVG(sentiment_score)::numeric, 2) AS avg_sentiment
                FROM metrics
                WHERE recorded_at > NOW() - INTERVAL '24 hours'
            """)

            # By-channel breakdown
            channels = await conn.fetch("""
                SELECT channel, COUNT(*) AS count,
                       ROUND(AVG(processing_latency_ms)::numeric, 0) AS avg_latency_ms
                FROM metrics
                WHERE recorded_at > NOW() - INTERVAL '24 hours'
                GROUP BY channel ORDER BY count DESC
            """)

            # Hourly volume (last 12h)
            hourly = await conn.fetch("""
                SELECT DATE_TRUNC('hour', recorded_at) AS hour, COUNT(*) AS count
                FROM metrics
                WHERE recorded_at > NOW() - INTERVAL '12 hours'
                GROUP BY 1 ORDER BY 1
            """)

            # Open tickets queue (top 20)
            open_tickets = await conn.fetch("""
                SELECT t.id, t.category, t.priority, t.source_channel,
                       t.status, t.created_at, t.escalation_reason
                FROM tickets t
                WHERE t.status IN ('open', 'escalated')
                ORDER BY
                    CASE t.priority WHEN 'critical' THEN 1 WHEN 'high' THEN 2
                                    WHEN 'medium' THEN 3 ELSE 4 END,
                    t.created_at
                LIMIT 20
            """)

        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "stats": {
                "total_24h": stats["total"] or 0,
                "escalated_24h": stats["escalated"] or 0,
                "resolved_24h": stats["resolved"] or 0,
                "avg_latency_ms": int(stats["avg_latency_ms"] or 0),
                "avg_sentiment": float(stats["avg_sentiment"] or 0),
                "escalation_rate_pct": round(
                    ((stats["escalated"] or 0) / max(stats["total"] or 1, 1)) * 100, 1
                ),
                "resolution_rate_pct": round(
                    ((stats["resolved"] or 0) / max(stats["total"] or 1, 1)) * 100, 1
                ),
            },
            "channels": [
                {"channel": r["channel"], "count": r["count"], "avg_latency_ms": int(r["avg_latency_ms"] or 0)}
                for r in channels
            ],
            "hourly_volume": [
                {"hour": r["hour"].isoformat(), "count": r["count"]}
                for r in hourly
            ],
            "open_tickets": [
                {
                    "id": str(t["id"]),
                    "category": t["category"],
                    "priority": t["priority"],
                    "channel": t["source_channel"],
                    "status": t["status"],
                    "created_at": t["created_at"].isoformat() if hasattr(t["created_at"], "isoformat") else str(t["created_at"]),
                    "escalation_reason": t["escalation_reason"],
                }
                for t in open_tickets
            ],
            "sla_targets": {
                "p95_latency_ms": 3000,
                "escalation_rate_max_pct": 20,
                "resolution_rate_min_pct": 99,
            },
        }
    except Exception as exc:
        logger.error("dashboard_live_error", error=str(exc))
        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "stats": {},
            "channels": [],
            "hourly_volume": [],
            "open_tickets": [],
            "error": str(exc),
        }
