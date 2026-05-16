"""
Customer Success Digital FTE – Core Agent
Built with OpenAI Agents SDK (or direct chat completions with tool calling).
Processes a normalized message and orchestrates all 11 skills.
"""
from __future__ import annotations

import json
import time
import structlog
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from production.config import get_settings
from production.agent.prompts import build_system_prompt
from production.agent.tools import (
    search_knowledge_base, KnowledgeSearchInput,
    identify_customer, IdentifyCustomerInput,
    get_customer_history, CustomerHistoryInput,
    create_ticket, CreateTicketInput,
    analyze_sentiment, SentimentInput,
    escalate_to_human, EscalateInput,
    format_response, FormatResponseInput,
    send_response, SendResponseInput,
    record_metric, RecordMetricInput,
)
from production.database.queries import (
    create_conversation,
    get_active_conversation,
    save_message,
    update_conversation_sentiment,
)

logger = structlog.get_logger(__name__)

# ── Tool dispatch map ──────────────────────────────────────────────────────────
TOOL_MAP = {
    "search_knowledge_base": (search_knowledge_base, KnowledgeSearchInput),
    "identify_customer": (identify_customer, IdentifyCustomerInput),
    "get_customer_history": (get_customer_history, CustomerHistoryInput),
    "create_ticket": (create_ticket, CreateTicketInput),
    "analyze_sentiment": (analyze_sentiment, SentimentInput),
    "escalate_to_human": (escalate_to_human, EscalateInput),
    "format_response": (format_response, FormatResponseInput),
    "send_response": (send_response, SendResponseInput),
    "record_metric": (record_metric, RecordMetricInput),
}

# ── OpenAI tool schemas ────────────────────────────────────────────────────────
OPENAI_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_knowledge_base",
            "description": "Search product documentation using vector similarity. Use when customer asks about features, API, billing, or troubleshooting.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Customer question"},
                    "max_results": {"type": "integer", "default": 5},
                    "category": {"type": "string", "enum": ["api", "billing", "features", "general"]},
                    "min_similarity": {"type": "number", "default": 0.5},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "identify_customer",
            "description": "Resolve customer identity across channels. Returns customer_id UUID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "email": {"type": "string"},
                    "phone": {"type": "string"},
                    "whatsapp_id": {"type": "string"},
                    "name": {"type": "string"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_customer_history",
            "description": "Fetch complete interaction history across all channels for context.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_id": {"type": "string"},
                    "max_messages": {"type": "integer", "default": 20},
                    "include_resolved": {"type": "boolean", "default": True},
                },
                "required": ["customer_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_ticket",
            "description": "Create support ticket. MUST be called at the start of every conversation.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_id": {"type": "string"},
                    "conversation_id": {"type": "string"},
                    "source_channel": {"type": "string", "enum": ["email", "whatsapp", "web_form"]},
                    "initial_message": {"type": "string"},
                    "priority": {"type": "string", "enum": ["low", "medium", "high"]},
                    "category": {"type": "string", "enum": ["general", "technical", "billing", "feedback", "bug"]},
                },
                "required": ["customer_id", "conversation_id", "source_channel", "initial_message"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "analyze_sentiment",
            "description": "Analyze customer message sentiment. Returns score -1.0 to 1.0 and escalation recommendation.",
            "parameters": {
                "type": "object",
                "properties": {
                    "message_text": {"type": "string"},
                    "conversation_history": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["message_text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "escalate_to_human",
            "description": "Escalate to human agent. Use for: pricing, refund, legal, negative sentiment, customer request, no solution.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticket_id": {"type": "string"},
                    "reason": {"type": "string", "enum": ["pricing", "refund", "legal", "sentiment", "customer_request", "no_solution"]},
                    "urgency": {"type": "string", "enum": ["normal", "high", "critical"], "default": "normal"},
                    "agent_notes": {"type": "string"},
                },
                "required": ["ticket_id", "reason"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "format_response",
            "description": "Format response for the target channel (length, tone, greeting, signature).",
            "parameters": {
                "type": "object",
                "properties": {
                    "response_content": {"type": "string"},
                    "target_channel": {"type": "string", "enum": ["email", "whatsapp", "web_form"]},
                    "customer_name": {"type": "string"},
                    "ticket_id": {"type": "string"},
                },
                "required": ["response_content", "target_channel"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "send_response",
            "description": "Deliver formatted response to customer. ALWAYS call this last before finishing.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticket_id": {"type": "string"},
                    "formatted_message": {"type": "string"},
                    "channel": {"type": "string", "enum": ["email", "whatsapp", "web_form"]},
                    "customer_identifier": {"type": "string"},
                    "subject": {"type": "string"},
                    "thread_id": {"type": "string"},
                    "conversation_id": {"type": "string"},
                },
                "required": ["ticket_id", "formatted_message", "channel", "customer_identifier"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "record_metric",
            "description": "Record operational metrics for this interaction.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticket_id": {"type": "string"},
                    "channel": {"type": "string"},
                    "processing_latency_ms": {"type": "integer"},
                    "knowledge_search_latency_ms": {"type": "integer"},
                    "sentiment_score": {"type": "number"},
                    "escalated": {"type": "boolean"},
                    "escalation_reason": {"type": "string"},
                    "tool_calls": {"type": "integer"},
                    "success": {"type": "boolean"},
                },
                "required": ["channel", "processing_latency_ms"],
            },
        },
    },
]


class AgentResult:
    """Result returned after processing a message."""
    def __init__(
        self,
        output: str,
        ticket_id: Optional[str],
        customer_id: Optional[str],
        conversation_id: Optional[str],
        escalated: bool,
        escalation_reason: Optional[str],
        sentiment_score: Optional[float],
        tool_calls_made: int,
        processing_latency_ms: int,
    ):
        self.output = output
        self.ticket_id = ticket_id
        self.customer_id = customer_id
        self.conversation_id = conversation_id
        self.escalated = escalated
        self.escalation_reason = escalation_reason
        self.sentiment_score = sentiment_score
        self.tool_calls_made = tool_calls_made
        self.processing_latency_ms = processing_latency_ms


async def _call_tool(tool_name: str, args: Dict[str, Any]) -> str:
    """Dispatch a tool call by name, validating args with the Pydantic model."""
    if tool_name not in TOOL_MAP:
        return json.dumps({"error": f"Unknown tool: {tool_name}"})
    func, model = TOOL_MAP[tool_name]
    try:
        validated = model(**args)
        result = await func(validated)
        return result if isinstance(result, str) else json.dumps(result)
    except Exception as exc:
        logger.error("tool_call_error", tool=tool_name, error=str(exc))
        return json.dumps({"error": str(exc)})


async def process_message(normalized_message: Dict[str, Any]) -> AgentResult:
    """
    Main entry point: process a single normalized customer message end-to-end.

    Flow:
    1. Identify/create customer
    2. Get/create conversation
    3. Save inbound message
    4. Run agent loop with tool calling
    5. Record metrics
    """
    t_start = time.monotonic()
    settings = get_settings()

    channel = normalized_message["channel"]
    customer_identifier = normalized_message["customer_identifier"]
    content = normalized_message["content"]
    customer_name = normalized_message.get("customer_name")
    metadata = normalized_message.get("metadata", {})

    # ── Step 1: Identify customer ──────────────────────────────────────────
    id_args: Dict[str, Any] = {"name": customer_name}
    if channel == "email":
        id_args["email"] = customer_identifier
    elif channel == "whatsapp":
        id_args["phone"] = customer_identifier
        id_args["whatsapp_id"] = metadata.get("whatsapp_id", customer_identifier)
    else:
        id_args["email"] = customer_identifier

    id_result = json.loads(await _call_tool("identify_customer", id_args))
    customer_id = id_result.get("customer_id")
    if not customer_id:
        logger.error("customer_identification_failed", identifier=customer_identifier)
        return AgentResult("", None, None, None, False, None, None, 0, 0)

    # ── Step 2: Get or create conversation ────────────────────────────────
    conv = await get_active_conversation(customer_id, channel)
    if not conv:
        conv = await create_conversation(customer_id, channel)
    conversation_id = str(conv["id"])

    # ── Step 3: Save inbound message ──────────────────────────────────────
    await save_message(
        conversation_id=conversation_id,
        role="customer",
        content=content,
        channel=channel,
        metadata=metadata,
    )

    # ── Step 4: Build system prompt & run agent loop ───────────────────────
    system_prompt = build_system_prompt(
        company_name=settings.company_name,
        channel=channel,
        customer_id=customer_id,
        timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    )

    messages: List[Dict[str, Any]] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": content},
    ]

    import openai
    client = openai.AsyncOpenAI(api_key=settings.openai_api_key)

    # State tracking across tool calls
    ticket_id: Optional[str] = None
    escalated = False
    escalation_reason: Optional[str] = None
    sentiment_score: Optional[float] = None
    tool_calls_count = 0
    final_output = ""

    # Agent loop – continue until no more tool calls
    for _ in range(20):  # max 20 tool call rounds
        response = await client.chat.completions.create(
            model=settings.openai_model,
            messages=messages,
            tools=OPENAI_TOOLS,
            tool_choice="auto",
            temperature=0.3,
        )
        msg = response.choices[0].message
        messages.append(msg.model_dump(exclude_none=True))

        if not msg.tool_calls:
            # Agent finished — no more tool calls
            final_output = msg.content or ""
            break

        # Process all tool calls in this round
        for tc in msg.tool_calls:
            tool_calls_count += 1
            fn_name = tc.function.name
            fn_args = json.loads(tc.function.arguments)

            # Inject runtime context into tool calls where needed
            if fn_name == "create_ticket":
                fn_args.setdefault("customer_id", customer_id)
                fn_args.setdefault("conversation_id", conversation_id)
                fn_args.setdefault("source_channel", channel)
            elif fn_name == "send_response":
                fn_args.setdefault("customer_identifier", customer_identifier)
                fn_args.setdefault("conversation_id", conversation_id)
                if channel == "email" and metadata.get("thread_id"):
                    fn_args.setdefault("thread_id", metadata["thread_id"])
                if ticket_id:
                    fn_args.setdefault("ticket_id", ticket_id)

            tool_result = await _call_tool(fn_name, fn_args)

            # Track state from tool results
            if fn_name == "create_ticket":
                tr = json.loads(tool_result)
                if "ticket_id" in tr:
                    ticket_id = tr["ticket_id"]
            elif fn_name == "analyze_sentiment":
                tr = json.loads(tool_result)
                sentiment_score = tr.get("sentiment_score")
                if conv:
                    await update_conversation_sentiment(conversation_id, sentiment_score or 0.5)
            elif fn_name == "escalate_to_human":
                tr = json.loads(tool_result)
                if tr.get("status") == "escalated":
                    escalated = True
                    escalation_reason = fn_args.get("reason")

            messages.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": tool_result,
            })

    # ── Step 5: Record metrics ─────────────────────────────────────────────
    latency_ms = int((time.monotonic() - t_start) * 1000)
    await _call_tool("record_metric", {
        "ticket_id": ticket_id,
        "channel": channel,
        "processing_latency_ms": latency_ms,
        "sentiment_score": sentiment_score,
        "escalated": escalated,
        "escalation_reason": escalation_reason,
        "tool_calls": tool_calls_count,
        "success": True,
    })

    logger.info(
        "message_processed",
        channel=channel,
        customer_id=customer_id,
        ticket_id=ticket_id,
        escalated=escalated,
        latency_ms=latency_ms,
    )

    return AgentResult(
        output=final_output,
        ticket_id=ticket_id,
        customer_id=customer_id,
        conversation_id=conversation_id,
        escalated=escalated,
        escalation_reason=escalation_reason,
        sentiment_score=sentiment_score,
        tool_calls_made=tool_calls_count,
        processing_latency_ms=latency_ms,
    )
