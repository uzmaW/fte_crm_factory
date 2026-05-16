"""
Unit tests for password reset token management.
"""
import hashlib
import pytest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch, AsyncMock, MagicMock

from production.integrations.password_reset import (
    generate_reset_token,
    create_reset_record,
    get_reset_record,
    mark_token_used,
    validate_and_reset,
)


class TestGenerateResetToken:
    def test_returns_plain_and_hash(self):
        plain, hashed = generate_reset_token()
        assert len(plain) > 0
        assert len(hashed) == 64  # SHA-256 hex length
        assert plain != hashed

    def test_hash_matches_plain(self):
        plain, hashed = generate_reset_token()
        expected = hashlib.sha256(plain.encode()).hexdigest()
        assert hashed == expected

    def test_unique_tokens(self):
        plain1, hash1 = generate_reset_token()
        plain2, hash2 = generate_reset_token()
        assert plain1 != plain2
        assert hash1 != hash2


class TestCreateResetRecord:
    @pytest.mark.asyncio
    async def test_creates_record(self):
        mock_conn = AsyncMock()
        mock_pool = MagicMock()
        mock_pool.acquire = MagicMock(return_value=AsyncMock(
            __aenter__=AsyncMock(return_value=mock_conn),
            __aexit__=AsyncMock(return_value=False),
        ))

        with patch("production.integrations.password_reset.get_pool", return_value=mock_pool):
            await create_reset_record(
                "test@example.com",
                "abc123hash",
                datetime.now(timezone.utc) + timedelta(hours=24),
            )
        mock_conn.execute.assert_called_once()


class TestGetResetRecord:
    @pytest.mark.asyncio
    async def test_returns_record(self):
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value={
            "email": "test@example.com",
            "token_hash": "abc123hash",
            "expires_at": datetime.now(timezone.utc) + timedelta(hours=24),
            "used": False,
        })
        mock_pool = MagicMock()
        mock_pool.acquire = MagicMock(return_value=AsyncMock(
            __aenter__=AsyncMock(return_value=mock_conn),
            __aexit__=AsyncMock(return_value=False),
        ))

        with patch("production.integrations.password_reset.get_pool", return_value=mock_pool):
            result = await get_reset_record("abc123hash")
        assert result["email"] == "test@example.com"
        assert result["used"] is False

    @pytest.mark.asyncio
    async def test_returns_none_for_invalid_hash(self):
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=None)
        mock_pool = MagicMock()
        mock_pool.acquire = MagicMock(return_value=AsyncMock(
            __aenter__=AsyncMock(return_value=mock_conn),
            __aexit__=AsyncMock(return_value=False),
        ))

        with patch("production.integrations.password_reset.get_pool", return_value=mock_pool):
            result = await get_reset_record("invalid_hash")
        assert result is None


class TestMarkTokenUsed:
    @pytest.mark.asyncio
    async def test_marks_used(self):
        mock_conn = AsyncMock()
        mock_pool = MagicMock()
        mock_pool.acquire = MagicMock(return_value=AsyncMock(
            __aenter__=AsyncMock(return_value=mock_conn),
            __aexit__=AsyncMock(return_value=False),
        ))

        with patch("production.integrations.password_reset.get_pool", return_value=mock_pool):
            await mark_token_used("abc123hash")
        mock_conn.execute.assert_called_once()
        call_sql = mock_conn.execute.call_args[0][0]
        assert "used = TRUE" in call_sql


class TestValidateAndReset:
    @pytest.mark.asyncio
    async def test_valid_token_resets_password(self):
        plain, hashed = generate_reset_token()
        expires_at = datetime.now(timezone.utc) + timedelta(hours=24)

        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value={
            "email": "user@example.com",
            "token_hash": hashed,
            "expires_at": expires_at,
            "used": False,
        })
        mock_pool = MagicMock()
        mock_pool.acquire = MagicMock(return_value=AsyncMock(
            __aenter__=AsyncMock(return_value=mock_conn),
            __aexit__=AsyncMock(return_value=False),
        ))

        with patch("production.integrations.password_reset.get_pool", return_value=mock_pool), \
             patch("production.integrations.password_reset.GoogleWorkspaceAdmin") as mock_ws:
            mock_ws.return_value.update_user_password.return_value = {}
            result = await validate_and_reset(plain, "NewSecurePass123!")
            assert result["success"] is True
            assert result["email"] == "user@example.com"

    @pytest.mark.asyncio
    async def test_used_token_rejected(self):
        plain, hashed = generate_reset_token()

        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value={
            "email": "user@example.com",
            "token_hash": hashed,
            "expires_at": datetime.now(timezone.utc) + timedelta(hours=24),
            "used": True,
        })
        mock_pool = MagicMock()
        mock_pool.acquire = MagicMock(return_value=AsyncMock(
            __aenter__=AsyncMock(return_value=mock_conn),
            __aexit__=AsyncMock(return_value=False),
        ))

        with patch("production.integrations.password_reset.get_pool", return_value=mock_pool):
            result = await validate_and_reset(plain, "NewSecurePass123!")
            assert result["success"] is False
            assert "already been used" in result["error"]

    @pytest.mark.asyncio
    async def test_expired_token_rejected(self):
        plain, hashed = generate_reset_token()

        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value={
            "email": "user@example.com",
            "token_hash": hashed,
            "expires_at": datetime.now(timezone.utc) - timedelta(hours=1),
            "used": False,
        })
        mock_pool = MagicMock()
        mock_pool.acquire = MagicMock(return_value=AsyncMock(
            __aenter__=AsyncMock(return_value=mock_conn),
            __aexit__=AsyncMock(return_value=False),
        ))

        with patch("production.integrations.password_reset.get_pool", return_value=mock_pool):
            result = await validate_and_reset(plain, "NewSecurePass123!")
            assert result["success"] is False
            assert "expired" in result["error"]

    @pytest.mark.asyncio
    async def test_invalid_token_rejected(self):
        with patch("production.integrations.password_reset.get_pool") as mock_get_pool:
            mock_conn = AsyncMock()
            mock_conn.fetchrow = AsyncMock(return_value=None)
            mock_pool = MagicMock()
            mock_pool.acquire = MagicMock(return_value=AsyncMock(
                __aenter__=AsyncMock(return_value=mock_conn),
                __aexit__=AsyncMock(return_value=False),
            ))
            mock_get_pool.return_value = mock_pool

            result = await validate_and_reset("nonexistent-token", "NewSecurePass123!")
            assert result["success"] is False
            assert "Invalid" in result["error"]
