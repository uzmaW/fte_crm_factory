"""
Unit tests for channel-aware response formatters.
"""
import pytest
from production.channels.normalizer import Channel
from production.agent.formatters import format_response


class TestEmailFormatting:
    def test_greeting_included(self):
        result = format_response("Here is the answer.", Channel.EMAIL, customer_name="Alice")
        assert "Dear Alice," in result

    def test_generic_greeting_without_name(self):
        result = format_response("Here is the answer.", Channel.EMAIL)
        assert "Dear Customer," in result

    def test_signature_included(self):
        result = format_response("Here is the answer.", Channel.EMAIL)
        assert "Support Team" in result

    def test_word_limit_enforced(self):
        long_content = " ".join(["word"] * 600)
        result = format_response(long_content, Channel.EMAIL)
        word_count = len(result.split())
        # Should be truncated (500 words + overhead)
        assert word_count < 560

    def test_short_content_not_truncated(self):
        content = "This is a short answer."
        result = format_response(content, Channel.EMAIL)
        assert content in result


class TestWhatsAppFormatting:
    def test_no_greeting(self):
        result = format_response("Quick answer.", Channel.WHATSAPP)
        assert "Dear" not in result

    def test_no_formal_signature(self):
        result = format_response("Quick answer.", Channel.WHATSAPP)
        assert "Best regards" not in result

    def test_trailing_help_prompt(self):
        result = format_response("Quick answer.", Channel.WHATSAPP)
        assert "Need more help" in result

    def test_char_limit_enforced(self):
        long_content = "x" * 1200
        result = format_response(long_content, Channel.WHATSAPP)
        # Content section should be max 1000 chars
        lines = result.split("\n")
        body = lines[0]
        assert len(body) <= 1003  # 1000 + "..."

    def test_shorter_than_email(self):
        content = "Here is a detailed explanation. " * 20
        email_resp = format_response(content, Channel.EMAIL)
        wa_resp = format_response(content, Channel.WHATSAPP)
        assert len(wa_resp) < len(email_resp)


class TestWebFormFormatting:
    def test_ticket_reference_shown(self):
        result = format_response("Answer here.", Channel.WEB_FORM, ticket_id="abc-123-def")
        assert "ABC" in result or "abc" in result.lower()

    def test_no_greeting(self):
        result = format_response("Answer here.", Channel.WEB_FORM)
        assert "Dear" not in result

    def test_signature_included(self):
        result = format_response("Answer here.", Channel.WEB_FORM)
        assert "AI Support" in result or "Support" in result
