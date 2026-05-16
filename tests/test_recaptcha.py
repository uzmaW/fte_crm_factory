"""
Unit tests for reCAPTCHA v3 verification.
"""
import pytest
from unittest.mock import patch, AsyncMock

from production.integrations.recaptcha import verify_recaptcha_token


class TestRecaptchaVerification:
    @pytest.mark.asyncio
    async def test_skipped_when_not_configured(self):
        with patch("production.integrations.recaptcha.get_settings") as mock_settings:
            mock_settings.return_value.recaptcha_secret_key = ""
            result = await verify_recaptcha_token("some-token")
            assert result["success"] is True
            assert result["score"] == 1.0

    @pytest.mark.asyncio
    async def test_valid_token_high_score(self):
        mock_response = AsyncMock()
        mock_response.json.return_value = {
            "success": True,
            "score": 0.9,
            "action": "submit",
        }

        with patch("production.integrations.recaptcha.get_settings") as mock_settings:
            mock_settings.return_value.recaptcha_secret_key = "test-secret"
            mock_settings.return_value.recaptcha_min_score = 0.5
            with patch("httpx.AsyncClient") as mock_client:
                mock_client.return_value.__aenter__.return_value = mock_response
                result = await verify_recaptcha_token("valid-token")
                assert result["success"] is True
                assert result["score"] == 0.9

    @pytest.mark.asyncio
    async def test_low_score_rejected(self):
        mock_response = AsyncMock()
        mock_response.json.return_value = {
            "success": True,
            "score": 0.2,
            "action": "submit",
        }

        with patch("production.integrations.recaptcha.get_settings") as mock_settings:
            mock_settings.return_value.recaptcha_secret_key = "test-secret"
            mock_settings.return_value.recaptcha_min_score = 0.5
            with patch("httpx.AsyncClient") as mock_client:
                mock_client.return_value.__aenter__.return_value = mock_response
                result = await verify_recaptcha_token("low-score-token")
                assert result["success"] is False
                assert result["score"] == 0.2

    @pytest.mark.asyncio
    async def test_failed_verification(self):
        mock_response = AsyncMock()
        mock_response.json.return_value = {
            "success": False,
            "score": 0.0,
            "action": "submit",
            "error-codes": ["timeout-or-duplicate"],
        }

        with patch("production.integrations.recaptcha.get_settings") as mock_settings:
            mock_settings.return_value.recaptcha_secret_key = "test-secret"
            with patch("httpx.AsyncClient") as mock_client:
                mock_client.return_value.__aenter__.return_value = mock_response
                result = await verify_recaptcha_token("expired-token")
                assert result["success"] is False
                assert "errors" in result
