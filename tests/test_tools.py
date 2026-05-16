"""
Unit tests for agent tools using mocked database and OpenAI calls.
"""
import json
import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from production.agent.tools import (
    search_knowledge_base, KnowledgeSearchInput,
    analyze_sentiment, SentimentInput,
    create_ticket, CreateTicketInput,
    escalate_to_human, EscalateInput,
    format_response, FormatResponseInput,
    send_response, SendResponseInput,
    identify_customer, IdentifyCustomerInput,
    get_customer_history, CustomerHistoryInput,
    _classify_priority, _classify_category,
)


# ── Helper classification tests (no mocking needed) ─────────────────────────

class TestClassifiers:
    def test_priority_high_keywords(self):
        assert _classify_priority("This is URGENT!") == "high"
        assert _classify_priority("System is down") == "high"
        assert _classify_priority("Critical bug") == "high"

    def test_priority_medium_default(self):
        assert _classify_priority("How do I reset my password?") == "medium"

    def test_category_billing(self):
        assert _classify_category("I need a refund for my invoice") == "billing"
        assert _classify_category("My payment failed") == "billing"

    def test_category_technical(self):
        assert _classify_category("API error 500 on my integration") == "technical"
        assert _classify_category("There's a bug in the export feature") == "technical"

    def test_category_general_default(self):
        assert _classify_category("Hello, how do I get started?") == "general"


# ── Knowledge base search ────────────────────────────────────────────────────

class TestKnowledgeBaseSearch:
    @pytest.mark.asyncio
    async def test_empty_query_returns_prompt(self):
        result = await search_knowledge_base(KnowledgeSearchInput(query="   "))
        assert "provide a search query" in result.lower()

    @pytest.mark.asyncio
    async def test_vector_search_called(self):
        mock_results = [
            {"title": "Password Reset", "content": "Go to login page...", "category": "general", "similarity": 0.92, "source_url": None}
        ]
        with patch("production.agent.tools._generate_embedding", return_value=[0.1] * 1536), \
             patch("production.agent.tools.search_knowledge_base_vector", return_value=mock_results):
            result = await search_knowledge_base(KnowledgeSearchInput(query="reset password"))
            assert "Password Reset" in result
            assert "0.92" in result

    @pytest.mark.asyncio
    async def test_fallback_to_keyword_search_when_embedding_fails(self):
        mock_results = [
            {"title": "API Keys", "content": "Go to Settings...", "category": "api", "similarity": 0.5, "source_url": None}
        ]
        with patch("production.agent.tools._generate_embedding", return_value=None), \
             patch("production.agent.tools.search_knowledge_base_keyword", return_value=mock_results):
            result = await search_knowledge_base(KnowledgeSearchInput(query="api key"))
            assert "API Keys" in result

    @pytest.mark.asyncio
    async def test_no_results_message(self):
        with patch("production.agent.tools._generate_embedding", return_value=[0.1] * 1536), \
             patch("production.agent.tools.search_knowledge_base_vector", return_value=[]):
            result = await search_knowledge_base(KnowledgeSearchInput(query="xyzzy gibberish"))
            assert "no relevant" in result.lower() or "escalat" in result.lower()


# ── Sentiment analysis ───────────────────────────────────────────────────────

class TestSentimentAnalysis:
    @pytest.mark.asyncio
    async def test_legal_keywords_trigger_escalation(self):
        result_str = await analyze_sentiment(SentimentInput(message_text="I will sue you if this isn't fixed."))
        result = json.loads(result_str)
        assert result["escalation_recommended"] is True
        assert result["legal_detected"] is True

    @pytest.mark.asyncio
    async def test_human_request_triggers_escalation(self):
        result_str = await analyze_sentiment(SentimentInput(message_text="I want to speak to a human agent now."))
        result = json.loads(result_str)
        assert result["escalation_recommended"] is True
        assert result["human_requested"] is True

    @pytest.mark.asyncio
    async def test_normal_message_no_escalation(self):
        happy_response = json.dumps({"score": 0.8, "emotions": ["satisfied"]})
        mock_resp = MagicMock()
        mock_resp.choices = [MagicMock(message=MagicMock(content=happy_response))]

        with patch("openai.AsyncOpenAI") as mock_openai:
            mock_client = AsyncMock()
            mock_openai.return_value = mock_client
            mock_client.chat.completions.create = AsyncMock(return_value=mock_resp)

            result_str = await analyze_sentiment(SentimentInput(message_text="Thanks, this is great!"))
            result = json.loads(result_str)
            assert result["escalation_recommended"] is False

    @pytest.mark.asyncio
    async def test_fallback_scoring_negative_keywords(self):
        # Simulate OpenAI failure → fallback scoring
        with patch("openai.AsyncOpenAI", side_effect=Exception("API down")):
            result_str = await analyze_sentiment(SentimentInput(message_text="This is terrible and awful."))
            result = json.loads(result_str)
            assert result["sentiment_score"] <= 0.3
            assert result["escalation_recommended"] is True


# ── Ticket creation ──────────────────────────────────────────────────────────

class TestCreateTicket:
    @pytest.mark.asyncio
    async def test_ticket_created_with_auto_classification(self):
        mock_ticket = {
            "id": "00000000-0000-0000-0000-000000000001",
            "category": "billing",
            "priority": "medium",
            "status": "open",
        }
        with patch("production.agent.tools.create_ticket_db", new_callable=AsyncMock, return_value=mock_ticket):
            result_str = await create_ticket(CreateTicketInput(
                customer_id="00000000-0000-0000-0000-000000000002",
                conversation_id="00000000-0000-0000-0000-000000000003",
                source_channel="email",
                initial_message="I need a refund for my invoice.",
            ))
            result = json.loads(result_str)
            assert "ticket_id" in result
            assert result["status"] == "open"

    @pytest.mark.asyncio
    async def test_high_priority_auto_detected(self):
        mock_ticket = {"id": "abc", "category": "technical", "priority": "high", "status": "open"}
        with patch("production.agent.tools.create_ticket_db", new_callable=AsyncMock, return_value=mock_ticket):
            result_str = await create_ticket(CreateTicketInput(
                customer_id="00000000-0000-0000-0000-000000000002",
                conversation_id="00000000-0000-0000-0000-000000000003",
                source_channel="whatsapp",
                initial_message="URGENT: our system is completely down!",
            ))
            result = json.loads(result_str)
            assert result["priority"] == "high"


# ── Escalation ───────────────────────────────────────────────────────────────

class TestEscalation:
    @pytest.mark.asyncio
    async def test_escalation_updates_ticket(self):
        mock_ticket = {"id": "abc", "source_channel": "email", "status": "escalated"}
        with patch("production.agent.tools.escalate_ticket", new_callable=AsyncMock), \
             patch("production.agent.tools.get_ticket", new_callable=AsyncMock, return_value=mock_ticket):
            result_str = await escalate_to_human(EscalateInput(
                ticket_id="00000000-0000-0000-0000-000000000001",
                reason="pricing",
                urgency="high",
            ))
            result = json.loads(result_str)
            assert result["status"] == "escalated"
            assert result["reason"] == "pricing"

    @pytest.mark.asyncio
    async def test_escalation_includes_human_message(self):
        with patch("production.agent.tools.escalate_ticket", new_callable=AsyncMock), \
             patch("production.agent.tools.get_ticket", new_callable=AsyncMock, return_value={}):
            result_str = await escalate_to_human(EscalateInput(
                ticket_id="00000000-0000-0000-0000-000000000001",
                reason="sentiment",
            ))
            result = json.loads(result_str)
            assert "human agent" in result["message"].lower()


# ── Format response ──────────────────────────────────────────────────────────

class TestFormatResponseTool:
    @pytest.mark.asyncio
    async def test_email_format(self):
        result = await format_response(FormatResponseInput(
            response_content="Here is your answer.",
            target_channel="email",
            customer_name="Bob",
        ))
        assert "Dear Bob" in result
        assert "Support Team" in result

    @pytest.mark.asyncio
    async def test_whatsapp_format(self):
        result = await format_response(FormatResponseInput(
            response_content="Quick answer.",
            target_channel="whatsapp",
        ))
        assert "Dear" not in result
        assert "Need more help" in result

    @pytest.mark.asyncio
    async def test_unknown_channel_defaults_to_webform(self):
        result = await format_response(FormatResponseInput(
            response_content="Answer.",
            target_channel="unknown_channel",
        ))
        assert isinstance(result, str)
        assert len(result) > 0
