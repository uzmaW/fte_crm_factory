"""
End-to-end tests that simulate full message processing across all channels.
Uses mocked OpenAI, DB, and delivery APIs.
"""
import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from production.channels.normalizer import MessageNormalizer, Channel


def make_openai_mock(tool_calls=None, final_text="Here is your answer."):
    """Helper to build a mock OpenAI chat completion response."""
    if tool_calls:
        msg = MagicMock()
        msg.tool_calls = tool_calls
        msg.content = None
        msg.model_dump = MagicMock(return_value={"role": "assistant", "tool_calls": []})
    else:
        msg = MagicMock()
        msg.tool_calls = None
        msg.content = final_text
        msg.model_dump = MagicMock(return_value={"role": "assistant", "content": final_text})

    response = MagicMock()
    response.choices = [MagicMock(message=msg)]
    return response


@pytest.fixture
def web_form_message():
    normalizer = MessageNormalizer()
    raw = {
        "email": "customer@example.com",
        "name": "Test User",
        "category": "general",
        "message": "How do I reset my password?",
        "priority": "medium",
        "form_id": "test-form-001",
    }
    return normalizer.normalize(raw, Channel.WEB_FORM).to_dict()


@pytest.fixture
def whatsapp_message():
    normalizer = MessageNormalizer()
    raw = {
        "from_phone": "+12025551234",
        "body": "Hi, I need help with my API key",
        "profile_name": "John",
        "sid": "SM001",
        "timestamp": "2026-02-20T10:00:00",
    }
    return normalizer.normalize(raw, Channel.WHATSAPP).to_dict()


@pytest.fixture
def email_message():
    normalizer = MessageNormalizer()
    raw = {
        "from_email": "user@corp.com",
        "from_name": "Corp User",
        "subject": "Billing question",
        "body": "I was charged twice this month. Please help.",
        "received_at": "2026-02-20T09:00:00",
        "thread_id": "thread-001",
        "message_id": "msg-001",
    }
    return normalizer.normalize(raw, Channel.EMAIL).to_dict()


class TestWebFormE2E:
    @pytest.mark.asyncio
    async def test_web_form_full_flow(self, web_form_message):
        """Web form message should be processed and response stored."""
        customer_id = "00000000-0000-0000-0000-000000000001"
        conv_id = "00000000-0000-0000-0000-000000000002"
        ticket_id = "00000000-0000-0000-0000-000000000003"

        final_resp = make_openai_mock(final_text="To reset your password, visit the login page and click Forgot Password.")

        with patch("production.agent.customer_success_agent.get_active_conversation",
                   new_callable=AsyncMock, return_value=None), \
             patch("production.agent.customer_success_agent.create_conversation",
                   new_callable=AsyncMock, return_value={"id": conv_id}), \
             patch("production.agent.customer_success_agent.save_message", new_callable=AsyncMock), \
             patch("production.agent.customer_success_agent.update_conversation_sentiment", new_callable=AsyncMock), \
             patch("production.agent.tools.find_customer_by_identifier", new_callable=AsyncMock, return_value=None), \
             patch("production.agent.tools.create_customer", new_callable=AsyncMock,
                   return_value={"id": customer_id, "name": "Test User", "email": "customer@example.com"}), \
             patch("production.agent.tools.create_ticket", new_callable=AsyncMock,
                   return_value={"id": ticket_id, "category": "general", "priority": "medium", "status": "open"}), \
             patch("production.agent.tools.get_customer_history", new_callable=AsyncMock, return_value=[]), \
             patch("production.agent.tools.record_metric", new_callable=AsyncMock), \
             patch("openai.AsyncOpenAI") as mock_openai_cls:

            mock_client = AsyncMock()
            mock_openai_cls.return_value = mock_client
            mock_client.chat.completions.create = AsyncMock(return_value=final_resp)
            mock_client.embeddings.create = AsyncMock(return_value=MagicMock(
                data=[MagicMock(embedding=[0.1] * 1536)]
            ))

            from production.agent.customer_success_agent import process_message
            result = await process_message(web_form_message)

        assert result.customer_id == customer_id
        assert result.conversation_id == conv_id
        assert result.processing_latency_ms >= 0


class TestPricingEscalationE2E:
    @pytest.mark.asyncio
    async def test_pricing_question_escalates(self, email_message):
        """Email about billing should trigger escalation."""
        customer_id = "00000000-0000-0000-0000-000000000011"
        conv_id = "00000000-0000-0000-0000-000000000012"
        ticket_id_val = "00000000-0000-0000-0000-000000000013"

        # Simulate agent calling escalate_to_human
        escalate_tc = MagicMock()
        escalate_tc.id = "call_001"
        escalate_tc.function.name = "escalate_to_human"
        escalate_tc.function.arguments = json.dumps({
            "ticket_id": ticket_id_val,
            "reason": "pricing",
            "urgency": "normal",
        })

        escalate_resp = make_openai_mock(tool_calls=[escalate_tc])
        final_resp = make_openai_mock(final_text="I've connected you with a billing specialist.")

        with patch("production.agent.customer_success_agent.get_active_conversation",
                   new_callable=AsyncMock, return_value={"id": conv_id}), \
             patch("production.agent.customer_success_agent.save_message", new_callable=AsyncMock), \
             patch("production.agent.customer_success_agent.update_conversation_sentiment", new_callable=AsyncMock), \
             patch("production.agent.tools.find_customer_by_identifier", new_callable=AsyncMock,
                   return_value={"id": customer_id, "name": "Corp User", "email": "user@corp.com"}), \
             patch("production.agent.tools.escalate_ticket", new_callable=AsyncMock), \
             patch("production.agent.tools.get_ticket", new_callable=AsyncMock,
                   return_value={"id": ticket_id_val, "source_channel": "email"}), \
             patch("production.agent.tools.record_metric", new_callable=AsyncMock), \
             patch("openai.AsyncOpenAI") as mock_openai_cls:

            mock_client = AsyncMock()
            mock_openai_cls.return_value = mock_client
            mock_client.chat.completions.create = AsyncMock(side_effect=[escalate_resp, final_resp])
            mock_client.embeddings.create = AsyncMock(return_value=MagicMock(
                data=[MagicMock(embedding=[0.1] * 1536)]
            ))

            from production.agent.customer_success_agent import process_message
            result = await process_message(email_message)

        assert result.escalated is True
        assert result.escalation_reason == "pricing"


class TestCrossChannelContinuity:
    def test_same_customer_identified_across_channels(self):
        """The same email should map to the same customer regardless of channel."""
        normalizer = MessageNormalizer()

        web_raw = {"email": "same@customer.com", "name": "Same", "category": "general", "message": "First question"}
        web_msg = normalizer.normalize(web_raw, Channel.WEB_FORM)

        email_raw = {
            "from_email": "same@customer.com",
            "subject": "Follow-up",
            "body": "Follow-up question",
            "received_at": "2026-02-20T12:00:00",
        }
        email_msg = normalizer.normalize(email_raw, Channel.EMAIL)

        assert web_msg.customer_identifier == email_msg.customer_identifier == "same@customer.com"
