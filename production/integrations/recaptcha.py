"""Google reCAPTCHA v3 verification."""
from __future__ import annotations

import httpx
import structlog

from production.config import get_settings

log = structlog.get_logger(__name__)


async def verify_recaptcha_token(token: str) -> dict:
    settings = get_settings()

    if not settings.recaptcha_secret_key:
        log.warning("recaptcha_not_configured")
        return {"success": True, "score": 1.0, "action": "unknown"}

    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.post(
            "https://www.google.com/recaptcha/api/siteverify",
            data={
                "secret": settings.recaptcha_secret_key,
                "response": token,
            },
        )
        result = resp.json()

    success = result.get("success", False)
    score = result.get("score", 0.0)
    action = result.get("action", "unknown")

    if not success:
        error_codes = result.get("error-codes", [])
        log.warning("recaptcha_verification_failed", errors=error_codes)
        return {"success": False, "score": score, "action": action, "errors": error_codes}

    if score < settings.recaptcha_min_score:
        log.warning("recaptcha_score_below_threshold", score=score, threshold=settings.recaptcha_min_score)
        return {"success": False, "score": score, "action": action}

    log.info("recaptcha_verified", score=score, action=action)
    return {"success": True, "score": score, "action": action}
