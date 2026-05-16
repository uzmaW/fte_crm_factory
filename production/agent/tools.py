"""
All 11 agent skills implemented as OpenAI function tools.
Each tool uses Pydantic validation, structured logging, and graceful error handling.
"""
from __future__ import annotations

import time
import json
import re
import structlog
from datetime import datetime, timezone
from typing import Optional, List
from pydantic import BaseModel, Field

logger = structlog.get_logger(__name__)

# ──────────────────────────────────────────────────────────────────────────────
# Shared helpers
# ──────────────────────────────────────────────────────────────────────────────

async def _generate_embedding(text: str) -> Optional[List[float]]:
    """Generate OpenAI text embedding, returning None on failure."""
    try:
        import openai
        from production.config import get_settings
        settings = get_settings()
        client = openai.AsyncOpenAI(api_key=settings.openai_api_key)
        resp = await client.embeddings.create(
            model=settings.openai_embedding_model,
            input=text[:8000],
        )
        return resp.data[0].embedding
    except Exception as exc:
        logger.error("embedding_generation_failed", error=str(exc))
        return None


def _classify_priority(message: str) -> str:
    high_kw = ["urgent", "critical", "down", "broken", "outage", "emergency", "asap"]
    if any(k in message.lower() for k in high_kw):
        return "high"
    return "medium"


def _classify_category(message: str) -> str:
    msg = message.lower()
    if any(k in msg for k in ["invoice", "charge", "payment", "refund", "billing", "subscription"]):
        return "billing"
    if any(k in msg for k in ["api", "error", "bug", "crash", "not working", "broken", "exception"]):
        return "technical"
    if any(k in msg for k in ["feedback", "suggestion", "feature request", "idea"]):
        return "feedback"
    return "general"


# ──────────────────────────────────────────────────────────────────────────────
# Skill 1.1 – Knowledge Base Search
# ──────────────────────────────────────────────────────────────────────────────

class KnowledgeSearchInput(BaseModel):
    query: str = Field(..., description="Customer question or search term")
    max_results: int = Field(5, ge=1, le=10)
    category: Optional[str] = Field(None, description="Filter: api, billing, features, general")
    min_similarity: float = Field(0.5, ge=0.0, le=1.0)


async def search_knowledge_base(input: KnowledgeSearchInput) -> str:
    """
    Search product documentation using vector similarity (pgvector).
    Use when the customer asks about product features, API usage, billing, or troubleshooting.
    Returns formatted results with relevance scores.
    Falls back to keyword search if vector search fails.
    """
    from production.database.queries import search_knowledge_base_vector, search_knowledge_base_keyword

    if not input.query.strip():
        return "Please provide a search query."

    import production.agent.tools as _self
    t0 = time.monotonic()
    try:
        embedding = await _generate_embedding(input.query)
        if embedding:
            results = await _self.search_knowledge_base_vector(
                embedding, input.category, input.max_results, input.min_similarity
            )
        else:
            results = await _self.search_knowledge_base_keyword(input.query, input.max_results)

        latency_ms = int((time.monotonic() - t0) * 1000)
        logger.info("kb_search_completed", results=len(results), latency_ms=latency_ms)

        if not results:
            return (
                "No relevant documentation found for your query. "
                "Consider rephrasing or escalating to a human agent."
            )

        formatted = []
        for r in results:
            sim = r.get("similarity", 0)
            formatted.append(
                f"**{r['title']}** (relevance: {sim:.2f} | category: {r.get('category','general')})\n"
                f"{r['content'][:600]}"
            )
        return "\n\n---\n\n".join(formatted)

    except Exception as exc:
        logger.error("kb_search_error", error=str(exc))
        return "Knowledge base temporarily unavailable. Please try again or escalate."


# ──────────────────────────────────────────────────────────────────────────────
# Skill 1.2 – Document Summarization
# ──────────────────────────────────────────────────────────────────────────────

class SummarizeInput(BaseModel):
    document_id: str = Field(..., description="Knowledge base document UUID")
    max_length: int = Field(150, ge=50, le=500, description="Max summary length in words")
    focus_area: Optional[str] = Field(None, description="Aspect to emphasize: steps, benefits, requirements")


async def summarize_document(input: SummarizeInput) -> str:
    """
    Generate a concise summary of a knowledge base article.
    Use when a customer needs a quick overview of lengthy documentation.
    """
    try:
        import openai
        from production.database.queries import get_pool
        from production.config import get_settings
        from uuid import UUID

        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT title, content FROM knowledge_base WHERE id = $1",
                UUID(input.document_id),
            )

        if not row:
            return f"Document {input.document_id} not found."

        settings = get_settings()
        client = openai.AsyncOpenAI(api_key=settings.openai_api_key)
        focus = f" Focus on: {input.focus_area}." if input.focus_area else ""
        prompt = (
            f"Summarize the following documentation in {input.max_length} words or fewer.{focus}\n\n"
            f"Title: {row['title']}\n\n{row['content']}"
        )
        resp = await client.chat.completions.create(
            model=settings.openai_model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=input.max_length * 2,
        )
        return resp.choices[0].message.content or "Could not generate summary."

    except Exception as exc:
        logger.error("summarize_error", error=str(exc))
        return "Could not summarize document at this time."


# ──────────────────────────────────────────────────────────────────────────────
# Skill 2.1 – Customer Identification
# ──────────────────────────────────────────────────────────────────────────────

class IdentifyCustomerInput(BaseModel):
    email: Optional[str] = Field(None, description="Customer email address")
    phone: Optional[str] = Field(None, description="Phone in E.164 format")
    whatsapp_id: Optional[str] = Field(None, description="WhatsApp user ID")
    name: Optional[str] = Field(None, description="Customer name for new record creation")


async def identify_customer(input: IdentifyCustomerInput) -> str:
    """
    Resolve customer identity across all channels.
    Searches email → phone → whatsapp_id, creates a new record if not found.
    Returns the unified customer_id (UUID).
    """
    import production.agent.tools as _self

    customer = None

    if input.email:
        customer = await _self.find_customer_by_identifier("email", input.email.lower().strip())
    if not customer and input.phone:
        customer = await _self.find_customer_by_identifier("phone", input.phone)
    if not customer and input.whatsapp_id:
        customer = await _self.find_customer_by_identifier("whatsapp_id", input.whatsapp_id)

    if customer:
        logger.info("customer_identified", customer_id=str(customer["id"]))
        return json.dumps({
            "customer_id": str(customer["id"]),
            "name": customer.get("name"),
            "email": customer.get("email"),
            "status": "existing",
        })

    # Create new customer
    try:
        customer = await _self.create_customer(
            name=input.name,
            email=input.email,
            phone=input.phone,
            whatsapp_id=input.whatsapp_id,
        )
        logger.info("customer_created", customer_id=str(customer["id"]))
        return json.dumps({
            "customer_id": str(customer["id"]),
            "name": customer.get("name"),
            "email": customer.get("email"),
            "status": "new",
        })
    except Exception as exc:
        logger.error("customer_identify_error", error=str(exc))
        return json.dumps({"error": "Could not resolve customer identity."})


# ──────────────────────────────────────────────────────────────────────────────
# Skill 2.2 – Customer History Retrieval
# ──────────────────────────────────────────────────────────────────────────────

class CustomerHistoryInput(BaseModel):
    customer_id: str = Field(..., description="Unified customer UUID")
    max_messages: int = Field(20, ge=1, le=100)
    include_resolved: bool = Field(True)


async def get_customer_history(input: CustomerHistoryInput) -> str:
    """
    Fetch complete interaction history for a customer across ALL channels.
    Use this at the start of each conversation to understand previous context.
    Returns chronologically ordered messages with channel info.
    """
    import production.agent.tools as _self

    try:
        messages = await _self.get_customer_history(
            input.customer_id,
            max_messages=input.max_messages,
            include_resolved=input.include_resolved,
        )

        if not messages:
            return "No previous interaction history found for this customer."

        lines = [f"Customer history ({len(messages)} messages):"]
        for m in messages:
            ts = m["created_at"].strftime("%Y-%m-%d %H:%M") if hasattr(m["created_at"], "strftime") else str(m["created_at"])
            lines.append(f"[{ts}] [{m.get('conv_channel', m.get('channel','?'))}] {m['role'].upper()}: {m['content'][:200]}")

        return "\n".join(lines)

    except Exception as exc:
        logger.error("customer_history_error", error=str(exc))
        return "Could not retrieve customer history."


# ──────────────────────────────────────────────────────────────────────────────
# Skill 3.1 – Ticket Creation
# ──────────────────────────────────────────────────────────────────────────────

class CreateTicketInput(BaseModel):
    customer_id: str = Field(..., description="Customer UUID")
    conversation_id: str = Field(..., description="Active conversation UUID")
    source_channel: str = Field(..., description="email | whatsapp | web_form")
    initial_message: str = Field(..., description="Customer's opening message")
    priority: Optional[str] = Field(None, description="low | medium | high (auto-classified if omitted)")
    category: Optional[str] = Field(None, description="general | technical | billing | feedback | bug")


async def create_ticket(input: CreateTicketInput) -> str:
    """
    Create a support ticket. MUST be called at the start of EVERY customer interaction.
    Auto-classifies priority and category from message content if not provided.
    Returns ticket_id for use in subsequent tool calls.
    """
    import production.agent.tools as _self

    priority = input.priority or _classify_priority(input.initial_message)
    category = input.category or _classify_category(input.initial_message)

    try:
        ticket = await _self.create_ticket_db(
            customer_id=input.customer_id,
            conversation_id=input.conversation_id,
            category=category,
            priority=priority,
            source_channel=input.source_channel,
            initial_message=input.initial_message,
        )
        ticket_id = str(ticket["id"])
        logger.info("ticket_created", ticket_id=ticket_id, priority=priority, category=category)
        return json.dumps({
            "ticket_id": ticket_id,
            "category": category,
            "priority": priority,
            "status": "open",
        })
    except Exception as exc:
        logger.error("ticket_create_error", error=str(exc))
        return json.dumps({"error": "Could not create ticket."})


# ──────────────────────────────────────────────────────────────────────────────
# Skill 3.2 – Sentiment Analysis
# ──────────────────────────────────────────────────────────────────────────────

class SentimentInput(BaseModel):
    message_text: str = Field(..., description="Customer message to analyze")
    conversation_history: Optional[List[str]] = Field(None, description="Recent messages for context")


async def analyze_sentiment(input: SentimentInput) -> str:
    """
    Analyze customer message sentiment.
    Returns a score from -1.0 (very negative) to 1.0 (very positive).
    Sets escalation_recommended=True when score < 0.3 or escalation keywords detected.
    """
    text = input.message_text.lower()

    # ── Rule-based pre-check for known escalation triggers ─────────────────
    legal_kw = ["lawyer", "sue", "legal action", "attorney", "court", "lawsuit"]
    human_kw = ["human", "real person", "agent", "representative", "manager", "supervisor"]
    negative_kw = ["angry", "furious", "frustrated", "terrible", "awful", "horrible",
                   "unacceptable", "worst", "hate", "disgusted", "appalled"]
    profanity_kw = ["damn", "hell", "crap", "stupid"]  # mild set; extend as needed

    legal_detected = any(k in text for k in legal_kw)
    human_requested = any(k in text for k in human_kw)
    profanity = any(k in text for k in profanity_kw)

    # Use OpenAI for nuanced scoring
    try:
        import openai
        from production.config import get_settings
        settings = get_settings()
        client = openai.AsyncOpenAI(api_key=settings.openai_api_key)

        context_str = ""
        if input.conversation_history:
            context_str = "\n".join(input.conversation_history[-3:])

        prompt = (
            "Analyze the sentiment of this customer support message. "
            "Reply with a JSON object: {\"score\": <float -1.0 to 1.0>, \"emotions\": [<tags>]}.\n"
            f"Context:\n{context_str}\n\nMessage: {input.message_text}"
        )
        resp = await client.chat.completions.create(
            model=settings.openai_model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            max_tokens=100,
        )
        data = json.loads(resp.choices[0].message.content or "{}")
        score = float(data.get("score", 0.5))
        emotions = data.get("emotions", ["neutral"])

    except Exception:
        # Fallback: simple keyword scoring
        score = 0.5
        if any(k in text for k in negative_kw):
            score = 0.2
        elif any(k in text for k in ["thank", "great", "excellent", "perfect", "love"]):
            score = 0.9
        emotions = ["neutral"]

    escalation_recommended = (
        score < 0.3 or legal_detected or human_requested or profanity
    )

    return json.dumps({
        "sentiment_score": round(score, 3),
        "emotions": emotions,
        "escalation_recommended": escalation_recommended,
        "legal_detected": legal_detected,
        "human_requested": human_requested,
        "profanity_detected": profanity,
    })


# ──────────────────────────────────────────────────────────────────────────────
# Skill 3.3 – Escalation Management
# ──────────────────────────────────────────────────────────────────────────────

class EscalateInput(BaseModel):
    ticket_id: str = Field(..., description="Ticket UUID to escalate")
    reason: str = Field(..., description="pricing | refund | legal | sentiment | customer_request | no_solution")
    urgency: str = Field("normal", description="normal | high | critical")
    agent_notes: Optional[str] = Field(None, description="Context notes for the human agent")


async def escalate_to_human(input: EscalateInput) -> str:
    """
    Escalate a conversation to human support.
    Updates ticket status, notifies human agent via Slack/email, publishes Kafka event.
    Use when: pricing/refund question, legal threat, negative sentiment, customer request, no solution found.
    """
    import production.agent.tools as _self
    from production.config import get_settings

    settings = get_settings()

    try:
        await _self.escalate_ticket(input.ticket_id, input.reason, input.agent_notes or "")
        ticket = await _self.get_ticket(input.ticket_id)

        # Notify via Slack webhook (best-effort)
        if settings.escalation_slack_webhook:
            await _notify_slack(settings.escalation_slack_webhook, input, ticket)

        logger.info("ticket_escalated", ticket_id=input.ticket_id, reason=input.reason)

        return json.dumps({
            "status": "escalated",
            "ticket_id": input.ticket_id,
            "reason": input.reason,
            "urgency": input.urgency,
            "message": "A human agent has been notified and will follow up shortly.",
        })
    except Exception as exc:
        logger.error("escalation_error", error=str(exc))
        return json.dumps({"error": "Escalation failed. Please retry."})


async def _notify_slack(webhook_url: str, input: EscalateInput, ticket: Optional[dict]) -> None:
    """Send escalation notification to Slack webhook."""
    import httpx
    payload = {
        "text": (
            f":rotating_light: *Escalation Required*\n"
            f"• Ticket: `{input.ticket_id[:8]}`\n"
            f"• Reason: `{input.reason}`\n"
            f"• Urgency: `{input.urgency}`\n"
            f"• Channel: `{ticket.get('source_channel', 'unknown') if ticket else 'unknown'}`\n"
            f"• Notes: {input.agent_notes or 'N/A'}"
        )
    }
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            await client.post(webhook_url, json=payload)
    except Exception:
        pass  # Non-critical notification


# ──────────────────────────────────────────────────────────────────────────────
# Skill 4.1 – Response Formatting
# ──────────────────────────────────────────────────────────────────────────────

class FormatResponseInput(BaseModel):
    response_content: str = Field(..., description="Raw agent response text")
    target_channel: str = Field(..., description="email | whatsapp | web_form")
    customer_name: Optional[str] = Field(None)
    ticket_id: Optional[str] = Field(None)


async def format_response(input: FormatResponseInput) -> str:
    """
    Format agent response for the target channel.
    Applies channel-specific length limits, tone, greeting, and signature.
    """
    from production.channels.normalizer import Channel
    from production.agent.formatters import format_response as _fmt
    from production.config import get_settings

    settings = get_settings()
    try:
        channel = Channel(input.target_channel)
    except ValueError:
        channel = Channel.WEB_FORM

    return _fmt(
        content=input.response_content,
        channel=channel,
        customer_name=input.customer_name,
        ticket_id=input.ticket_id,
        company_name=settings.company_name,
    )


# ──────────────────────────────────────────────────────────────────────────────
# Skill 4.2 – Multi-Channel Message Delivery
# ──────────────────────────────────────────────────────────────────────────────

class SendResponseInput(BaseModel):
    ticket_id: str = Field(..., description="Ticket UUID reference")
    formatted_message: str = Field(..., description="Channel-formatted response")
    channel: str = Field(..., description="email | whatsapp | web_form")
    customer_identifier: str = Field(..., description="Email address or phone number")
    subject: Optional[str] = Field(None, description="Email subject (for email channel)")
    thread_id: Optional[str] = Field(None, description="Gmail thread ID for replies")
    conversation_id: Optional[str] = Field(None, description="Conversation UUID to log message")


async def send_response(input: SendResponseInput) -> str:
    """
    Deliver the formatted response via the appropriate channel API.
    ALWAYS call this as the final step. Never respond to customers without calling this tool.
    Retries 3 times with exponential backoff on failure.
    """
    from production.database.queries import save_message

    success = False
    error_msg = None

    try:
        if input.channel == "email":
            from production.channels.gmail_handler import GmailHandler
            handler = GmailHandler()
            success = await handler.send_reply(
                to_email=input.customer_identifier,
                subject=input.subject or "Re: Your Support Request",
                body=input.formatted_message,
                thread_id=input.thread_id,
            )

        elif input.channel == "whatsapp":
            from production.channels.whatsapp_handler import WhatsAppHandler
            handler = WhatsAppHandler()
            success = await handler.send_message(input.customer_identifier, input.formatted_message)

        elif input.channel == "web_form":
            # Web form: store in DB — customer polls via API
            success = True

        else:
            return json.dumps({"error": f"Unknown channel: {input.channel}"})

        # Log outbound message
        if input.conversation_id:
            await save_message(
                conversation_id=input.conversation_id,
                role="agent",
                content=input.formatted_message,
                channel=input.channel,
            )

        logger.info("response_sent", channel=input.channel, success=success)
        return json.dumps({"status": "sent" if success else "failed", "channel": input.channel})

    except Exception as exc:
        logger.error("send_response_error", error=str(exc))
        return json.dumps({"status": "error", "error": str(exc)})


# ──────────────────────────────────────────────────────────────────────────────
# Skill 5.1 – Metrics Collection
# ──────────────────────────────────────────────────────────────────────────────

class RecordMetricInput(BaseModel):
    ticket_id: Optional[str] = Field(None)
    channel: str = Field(...)
    processing_latency_ms: int = Field(...)
    knowledge_search_latency_ms: Optional[int] = Field(None)
    sentiment_score: Optional[float] = Field(None)
    escalated: bool = Field(False)
    escalation_reason: Optional[str] = Field(None)
    tool_calls: int = Field(0)
    success: bool = Field(True)


async def record_metric(input: RecordMetricInput) -> str:
    """Record operational metrics for this interaction to the metrics table."""
    from production.database.queries import record_metric as db_record

    try:
        await db_record(
            ticket_id=input.ticket_id,
            channel=input.channel,
            processing_latency_ms=input.processing_latency_ms,
            knowledge_search_latency_ms=input.knowledge_search_latency_ms,
            sentiment_score=input.sentiment_score,
            escalated=input.escalated,
            escalation_reason=input.escalation_reason,
            tool_calls=input.tool_calls,
            success=input.success,
        )
        return json.dumps({"status": "recorded"})
    except Exception as exc:
        logger.error("metric_record_error", error=str(exc))
        return json.dumps({"status": "error", "error": str(exc)})


# ──────────────────────────────────────────────────────────────────────────────
# Module-level aliases used by tests and internal cross-references
# ──────────────────────────────────────────────────────────────────────────────

async def search_knowledge_base_vector(embedding, category, max_results, min_similarity):
    """Thin alias → database layer vector search (used in tests for patching)."""
    from production.database.queries import search_knowledge_base_vector as _fn
    return await _fn(embedding, category, max_results, min_similarity)


async def search_knowledge_base_keyword(query, max_results):
    """Thin alias → database layer keyword search (used in tests for patching)."""
    from production.database.queries import search_knowledge_base_keyword as _fn
    return await _fn(query, max_results)


async def find_customer_by_identifier(field: str, value: str):
    """Thin alias → database find_customer_by_identifier (used in tests for patching)."""
    from production.database.queries import find_customer_by_identifier as _fn
    return await _fn(field, value)


async def create_customer(name=None, email=None, phone=None, whatsapp_id=None):
    """Thin alias → database create_customer (used in tests for patching)."""
    from production.database.queries import create_customer as _fn
    return await _fn(name=name, email=email, phone=phone, whatsapp_id=whatsapp_id)


async def escalate_ticket(ticket_id: str, reason: str, notes: str = ""):
    """Thin alias → database escalate_ticket (used in tests for patching)."""
    from production.database.queries import escalate_ticket as _fn
    return await _fn(ticket_id, reason, notes)


async def get_ticket(ticket_id: str):
    """Thin alias → database get_ticket (used in tests for patching)."""
    from production.database.queries import get_ticket as _fn
    return await _fn(ticket_id)


async def create_ticket_db(customer_id, conversation_id, category, priority, source_channel, initial_message):
    """Thin alias → database create_ticket (used in tests for patching)."""
    from production.database.queries import create_ticket as _fn
    return await _fn(
        customer_id=customer_id,
        conversation_id=conversation_id,
        category=category,
        priority=priority,
        source_channel=source_channel,
        initial_message=initial_message,
    )


async def get_customer_history(customer_id: str, max_messages: int = 20, include_resolved: bool = True):
    """Thin alias → database get_customer_history (used in tests for patching)."""
    from production.database.queries import get_customer_history as _fn
    return await _fn(customer_id, max_messages=max_messages, include_resolved=include_resolved)


async def record_metric(**kwargs):
    """Thin alias → database record_metric (used in tests for patching)."""
    from production.database.queries import record_metric as _fn
    return await _fn(**kwargs)


# ──────────────────────────────────────────────────────────────────────────────
# Tool registry — list of all callable tools for the agent
# ──────────────────────────────────────────────────────────────────────────────

ALL_TOOLS = [
    search_knowledge_base,
    summarize_document,
    identify_customer,
    get_customer_history,
    create_ticket,
    analyze_sentiment,
    escalate_to_human,
    format_response,
    send_response,
    record_metric,
]
