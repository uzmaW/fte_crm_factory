"""
Database access functions using asyncpg connection pool.
All queries are parameterized to prevent SQL injection.
"""
from __future__ import annotations

import asyncpg
import structlog
from typing import Optional, List, Dict, Any
from uuid import UUID
from functools import lru_cache

from production.config import get_settings

logger = structlog.get_logger(__name__)

_pool: Optional[asyncpg.Pool] = None


async def get_pool() -> asyncpg.Pool:
    """Return (or create) the shared connection pool."""
    global _pool
    if _pool is None:
        settings = get_settings()
        _pool = await asyncpg.create_pool(
            dsn=settings.database_url,
            min_size=settings.database_pool_min,
            max_size=settings.database_pool_max,
        )
        logger.info("database_pool_created", min=settings.database_pool_min, max=settings.database_pool_max)
    return _pool


async def close_pool() -> None:
    global _pool
    if _pool:
        await _pool.close()
        _pool = None


# ──────────────────────────────────────────────
# CUSTOMER QUERIES
# ──────────────────────────────────────────────

async def find_customer_by_identifier(identifier_type: str, identifier_value: str) -> Optional[Dict]:
    """Look up a customer via any identifier (email, phone, whatsapp_id)."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT c.* FROM customers c
            JOIN customer_identifiers ci ON ci.customer_id = c.id
            WHERE ci.identifier_type = $1 AND ci.identifier_value = $2
            """,
            identifier_type, identifier_value.lower().strip(),
        )
        return dict(row) if row else None


async def create_customer(
    name: Optional[str],
    email: Optional[str],
    phone: Optional[str],
    whatsapp_id: Optional[str],
) -> Dict:
    """Create a new customer and link their identifiers."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.transaction():
            row = await conn.fetchrow(
                """
                INSERT INTO customers (name, email, phone, whatsapp_id)
                VALUES ($1, $2, $3, $4)
                RETURNING *
                """,
                name,
                email.lower().strip() if email else None,
                phone,
                whatsapp_id,
            )
            customer = dict(row)

            # Link identifiers
            identifiers = []
            if email:
                identifiers.append(("email", email.lower().strip()))
            if phone:
                identifiers.append(("phone", phone))
            if whatsapp_id:
                identifiers.append(("whatsapp_id", whatsapp_id))

            for id_type, id_value in identifiers:
                await conn.execute(
                    """
                    INSERT INTO customer_identifiers (customer_id, identifier_type, identifier_value)
                    VALUES ($1, $2, $3)
                    ON CONFLICT (identifier_type, identifier_value) DO NOTHING
                    """,
                    customer["id"], id_type, id_value,
                )

            logger.info("customer_created", customer_id=str(customer["id"]))
            return customer


async def get_customer_by_id(customer_id: str) -> Optional[Dict]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM customers WHERE id = $1", UUID(customer_id))
        return dict(row) if row else None


# ──────────────────────────────────────────────
# CONVERSATION QUERIES
# ──────────────────────────────────────────────

async def create_conversation(customer_id: str, channel: str) -> Dict:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO conversations (customer_id, channel)
            VALUES ($1, $2)
            RETURNING *
            """,
            UUID(customer_id), channel,
        )
        return dict(row)


async def get_active_conversation(customer_id: str, channel: str) -> Optional[Dict]:
    """Return the most recent open conversation for a customer on a channel."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT * FROM conversations
            WHERE customer_id = $1 AND channel = $2 AND status = 'open'
            ORDER BY started_at DESC LIMIT 1
            """,
            UUID(customer_id), channel,
        )
        return dict(row) if row else None


async def update_conversation_status(conversation_id: str, status: str) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            UPDATE conversations
            SET status = $1, updated_at = NOW(),
                resolved_at = CASE WHEN $1 IN ('resolved', 'escalated') THEN NOW() ELSE resolved_at END
            WHERE id = $2
            """,
            status, UUID(conversation_id),
        )


async def update_conversation_sentiment(conversation_id: str, sentiment_score: float) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE conversations SET sentiment_score = $1, updated_at = NOW() WHERE id = $2",
            sentiment_score, UUID(conversation_id),
        )


# ──────────────────────────────────────────────
# MESSAGE QUERIES
# ──────────────────────────────────────────────

async def save_message(
    conversation_id: str,
    role: str,
    content: str,
    channel: str,
    sentiment_score: Optional[float] = None,
    metadata: Optional[Dict] = None,
) -> Dict:
    pool = await get_pool()
    async with pool.acquire() as conn:
        import json
        row = await conn.fetchrow(
            """
            INSERT INTO messages (conversation_id, role, content, channel, sentiment_score, metadata)
            VALUES ($1, $2, $3, $4, $5, $6)
            RETURNING *
            """,
            UUID(conversation_id), role, content, channel,
            sentiment_score, json.dumps(metadata or {}),
        )
        return dict(row)


async def get_conversation_messages(conversation_id: str, limit: int = 50) -> List[Dict]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT * FROM messages
            WHERE conversation_id = $1
            ORDER BY created_at ASC
            LIMIT $2
            """,
            UUID(conversation_id), limit,
        )
        return [dict(r) for r in rows]


async def get_customer_history(customer_id: str, max_messages: int = 20, include_resolved: bool = True) -> List[Dict]:
    """Return all messages for a customer across all conversations/channels."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        status_filter = "" if include_resolved else "AND c.status != 'resolved'"
        rows = await conn.fetch(
            f"""
            SELECT m.*, c.channel as conv_channel, c.status as conv_status
            FROM messages m
            JOIN conversations c ON c.id = m.conversation_id
            WHERE c.customer_id = $1 {status_filter}
            ORDER BY m.created_at DESC
            LIMIT $2
            """,
            UUID(customer_id), max_messages,
        )
        return [dict(r) for r in rows]


# ──────────────────────────────────────────────
# TICKET QUERIES
# ──────────────────────────────────────────────

async def create_ticket(
    customer_id: str,
    conversation_id: str,
    category: str,
    priority: str,
    source_channel: str,
    initial_message: str,
) -> Dict:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO tickets
                (customer_id, conversation_id, category, priority, source_channel, initial_message)
            VALUES ($1, $2, $3, $4, $5, $6)
            RETURNING *
            """,
            UUID(customer_id), UUID(conversation_id), category, priority, source_channel, initial_message,
        )
        return dict(row)


async def update_ticket_status(ticket_id: str, status: str) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE tickets SET status = $1, updated_at = NOW() WHERE id = $2",
            status, UUID(ticket_id),
        )


async def escalate_ticket(ticket_id: str, reason: str, notes: str = "") -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            UPDATE tickets
            SET status = 'escalated', escalation_reason = $1,
                escalation_notes = $2, escalated_at = NOW(), updated_at = NOW()
            WHERE id = $3
            """,
            reason, notes, UUID(ticket_id),
        )


async def get_ticket(ticket_id: str) -> Optional[Dict]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM tickets WHERE id = $1", UUID(ticket_id))
        return dict(row) if row else None


# ──────────────────────────────────────────────
# KNOWLEDGE BASE QUERIES
# ──────────────────────────────────────────────

async def search_knowledge_base_vector(
    embedding: List[float],
    category: Optional[str],
    max_results: int,
    min_similarity: float,
) -> List[Dict]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        if category:
            rows = await conn.fetch(
                """
                SELECT title, content, category, source_url,
                       1 - (embedding <=> $1::vector) AS similarity
                FROM knowledge_base
                WHERE is_active = TRUE AND category = $2
                  AND 1 - (embedding <=> $1::vector) >= $4
                ORDER BY embedding <=> $1::vector
                LIMIT $3
                """,
                embedding, category, max_results, min_similarity,
            )
        else:
            rows = await conn.fetch(
                """
                SELECT title, content, category, source_url,
                       1 - (embedding <=> $1::vector) AS similarity
                FROM knowledge_base
                WHERE is_active = TRUE
                  AND 1 - (embedding <=> $1::vector) >= $3
                ORDER BY embedding <=> $1::vector
                LIMIT $2
                """,
                embedding, max_results, min_similarity,
            )
        return [dict(r) for r in rows]


async def search_knowledge_base_keyword(query: str, max_results: int = 5) -> List[Dict]:
    """Fallback keyword search when vector search is unavailable."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT title, content, category, source_url,
                   ts_rank(to_tsvector('english', title || ' ' || content),
                            plainto_tsquery('english', $1)) AS similarity
            FROM knowledge_base
            WHERE is_active = TRUE
              AND to_tsvector('english', title || ' ' || content) @@ plainto_tsquery('english', $1)
            ORDER BY similarity DESC
            LIMIT $2
            """,
            query, max_results,
        )
        return [dict(r) for r in rows]


# ──────────────────────────────────────────────
# METRICS QUERIES
# ──────────────────────────────────────────────

async def record_metric(
    ticket_id: Optional[str],
    channel: str,
    processing_latency_ms: int,
    knowledge_search_latency_ms: Optional[int],
    sentiment_score: Optional[float],
    escalated: bool,
    escalation_reason: Optional[str],
    tool_calls: int,
    success: bool,
    error_message: Optional[str] = None,
) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO metrics (
                ticket_id, channel, processing_latency_ms,
                knowledge_search_latency_ms, sentiment_score,
                escalated, escalation_reason, tool_calls, success, error_message
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
            """,
            UUID(ticket_id) if ticket_id else None,
            channel, processing_latency_ms, knowledge_search_latency_ms,
            sentiment_score, escalated, escalation_reason, tool_calls, success, error_message,
        )


# ──────────────────────────────────────────────
# PASSWORD RESET TOKEN QUERIES
# ──────────────────────────────────────────────

async def create_password_reset_token(email: str, token_hash: str, expires_at) -> Dict:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO password_reset_tokens (email, token_hash, expires_at)
            VALUES ($1, $2, $3)
            RETURNING *
            """,
            email, token_hash, expires_at,
        )
        return dict(row)


async def get_password_reset_token(token_hash: str) -> Optional[Dict]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT email, token_hash, expires_at, used
            FROM password_reset_tokens
            WHERE token_hash = $1
            """,
            token_hash,
        )
        return dict(row) if row else None


async def mark_reset_token_used(token_hash: str) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE password_reset_tokens SET used = TRUE WHERE token_hash = $1",
            token_hash,
        )


async def cleanup_expired_reset_tokens() -> int:
    pool = await get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute(
            "DELETE FROM password_reset_tokens WHERE expires_at < NOW() OR used = TRUE"
        )
        deleted = int(result.split()[-1]) if result else 0
        logger.info("expired_tokens_cleaned", count=deleted)
        return deleted
