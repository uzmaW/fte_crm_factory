"""
Unit tests for MessageNormalizer – all three channels.
No external dependencies required.
"""
import pytest
from datetime import datetime, timezone
from production.channels.normalizer import MessageNormalizer, Channel, NormalizedMessage


@pytest.fixture
def normalizer():
    return MessageNormalizer()


class TestEmailNormalization:
    def test_basic_email(self, normalizer):
        raw = {
            "from_email": "Jane.Doe@Example.COM",
            "from_name": "Jane Doe",
            "subject": "Reset password",
            "body": "I cannot log in.",
            "received_at": "2026-02-20T10:00:00",
            "thread_id": "thread-123",
            "message_id": "msg-456",
        }
        msg = normalizer.normalize(raw, Channel.EMAIL)
        assert msg.channel == Channel.EMAIL
        assert msg.customer_identifier == "jane.doe@example.com"
        assert "Reset password" in msg.content
        assert "I cannot log in." in msg.content
        assert msg.customer_name == "Jane Doe"
        assert msg.metadata["thread_id"] == "thread-123"

    def test_email_lowercase_normalization(self, normalizer):
        raw = {
            "from_email": "USER@DOMAIN.IO",
            "subject": "Test",
            "body": "Hello",
            "received_at": "2026-02-20T10:00:00",
        }
        msg = normalizer.normalize(raw, Channel.EMAIL)
        assert msg.customer_identifier == "user@domain.io"

    def test_email_missing_received_at_defaults_to_now(self, normalizer):
        raw = {"from_email": "a@b.com", "subject": "Hi", "body": "Test"}
        msg = normalizer.normalize(raw, Channel.EMAIL)
        assert msg.timestamp is not None
        assert msg.timestamp.tzinfo is not None


class TestWhatsAppNormalization:
    def test_basic_whatsapp(self, normalizer):
        raw = {
            "from_phone": "+12025551234",
            "body": "Hey, I need help!",
            "profile_name": "John",
            "sid": "SM123",
            "timestamp": "2026-02-20T09:30:00",
        }
        msg = normalizer.normalize(raw, Channel.WHATSAPP)
        assert msg.channel == Channel.WHATSAPP
        assert msg.customer_identifier == "+12025551234"
        assert msg.content == "Hey, I need help!"
        assert msg.customer_name == "John"
        assert msg.metadata["message_sid"] == "SM123"

    def test_whatsapp_no_profile_name(self, normalizer):
        raw = {"from_phone": "+447911123456", "body": "Ping", "timestamp": "2026-02-20T08:00:00"}
        msg = normalizer.normalize(raw, Channel.WHATSAPP)
        assert msg.customer_name is None


class TestWebFormNormalization:
    def test_basic_webform(self, normalizer):
        raw = {
            "email": "customer@acme.com",
            "name": "Alice",
            "category": "billing",
            "message": "I was charged twice this month.",
            "priority": "high",
            "form_id": "form-789",
        }
        msg = normalizer.normalize(raw, Channel.WEB_FORM)
        assert msg.channel == Channel.WEB_FORM
        assert msg.customer_identifier == "customer@acme.com"
        assert "billing" in msg.content
        assert "I was charged twice" in msg.content
        assert msg.customer_name == "Alice"
        assert msg.metadata["priority"] == "high"

    def test_webform_timestamp_is_utc(self, normalizer):
        raw = {"email": "x@y.com", "name": "X", "category": "general", "message": "Hello there world"}
        msg = normalizer.normalize(raw, Channel.WEB_FORM)
        assert msg.timestamp.tzinfo is not None

    def test_webform_to_dict(self, normalizer):
        raw = {"email": "x@y.com", "name": "X", "category": "general", "message": "Hello there world"}
        msg = normalizer.normalize(raw, Channel.WEB_FORM)
        d = msg.to_dict()
        assert d["channel"] == "web_form"
        assert "timestamp" in d
        assert isinstance(d["metadata"], dict)
