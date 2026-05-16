"""Password reset token management and email delivery."""
from __future__ import annotations

import hashlib
import secrets
import structlog
from datetime import datetime, timedelta, timezone
from typing import Optional

log = structlog.get_logger(__name__)


def generate_reset_token() -> tuple[str, str]:
    token_plain = secrets.token_urlsafe(48)
    token_hash = hashlib.sha256(token_plain.encode()).hexdigest()
    return token_plain, token_hash


async def create_reset_record(email: str, token_hash: str, expires_at: datetime) -> None:
    from production.database.queries import get_pool

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO password_reset_tokens (email, token_hash, expires_at)
            VALUES ($1, $2, $3)
            """,
            email, token_hash, expires_at,
        )
    log.info("reset_token_created", email=email, expires_at=expires_at.isoformat())


async def get_reset_record(token_hash: str) -> Optional[dict]:
    from production.database.queries import get_pool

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


async def mark_token_used(token_hash: str) -> None:
    from production.database.queries import get_pool

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE password_reset_tokens SET used = TRUE WHERE token_hash = $1",
            token_hash,
        )
    log.info("reset_token_used", token_hash=token_hash[:8])


async def send_reset_email(email: str, reset_link: str) -> bool:
    from production.config import get_settings
    from production.channels.gmail_handler import GmailHandler

    settings = get_settings()
    body = (
        f"Hi there,\n\n"
        f"You have requested to reset your password for your {settings.company_name} account.\n\n"
        f"Click the link below to set a new password (valid for 24 hours):\n\n"
        f"{reset_link}\n\n"
        f"If you did not request this, please ignore this email.\n\n"
        f"--- {settings.company_name} IT Team"
    )

    handler = GmailHandler()
    success = await handler.send_reply(
        to_email=email,
        subject=f"[{settings.company_name}] Reset Your Password",
        body=body,
    )

    if success:
        log.info("reset_email_sent", email=email)
    else:
        log.error("reset_email_failed", email=email)

    return success


async def validate_and_reset(token_plain: str, new_password: str) -> dict:
    token_hash = hashlib.sha256(token_plain.encode()).hexdigest()
    record = await get_reset_record(token_hash)

    if not record:
        return {"success": False, "error": "Invalid or expired reset token."}

    if record["used"]:
        return {"success": False, "error": "This reset token has already been used."}

    if record["expires_at"] < datetime.now(timezone.utc):
        return {"success": False, "error": "This reset token has expired."}

    from production.integrations.google_workspace import GoogleWorkspaceAdmin

    workspace = GoogleWorkspaceAdmin()
    try:
        workspace.update_user_password(record["email"], new_password)
        await mark_token_used(token_hash)
        log.info("password_reset_completed", email=record["email"])
        return {"success": True, "email": record["email"]}
    except Exception as exc:
        log.error("workspace_password_reset_failed", email=record["email"], error=str(exc))
        return {"success": False, "error": f"Failed to update password: {str(exc)}"}
