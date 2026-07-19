import pytest
from unittest.mock import Mock, AsyncMock

from app.agents.intent_agent import IntentAgent
from app.agents.orchestrator import OrchestratorAgent
from app.agents.retrieval_agent import RetrievalAgent
from app.agents.authority_agent import AuthorityAgent
from app.agents.complaint_agent import ComplaintAgent

@pytest.fixture
def mock_llm_service():
    """Mock LLM service"""
    mock = Mock()
    mock.generate_response = AsyncMock(return_value='{"primary_intent": "legal_explanation", "confidence": 0.9, "entities": {}, "secondary_intents": []}')
    mock.generate_with_context = AsyncMock(return_value="This is a test response.")
    return mock

@pytest.fixture
def mock_translation_service():
    """Mock translation service"""
    mock = Mock()
    mock.detect_language = Mock(return_value="en")
    mock.translate = AsyncMock(return_value="Translated text")
    return mock

@pytest.fixture
def intent_agent(mock_llm_service):
    """Create intent agent"""
    return IntentAgent(mock_llm_service)

@pytest.mark.asyncio
async def test_intent_classification(intent_agent):
    """Test intent classification"""
    result = await intent_agent.classify("What is the procedure for filing a consumer complaint?")
    
    assert "primary_intent" in result
    assert "confidence" in result
    assert result["primary_intent"] in [
        "legal_explanation", "procedure_guidance", "complaint_drafting"
    ]

@pytest.mark.asyncio
async def test_retrieval_agent():
    """Test retrieval agent"""
    mock_crawler = Mock()
    mock_crawler.crawl_page = AsyncMock(return_value={
        "url": "https://example.com",
        "title": "Test Page",
        "content": "Test content about legal procedures.",
        "content_hash": "hash123"
    })
    mock_crawler.extract_relevant_info = AsyncMock(return_value="Relevant legal information")
    
    mock_cache = Mock()
    mock_cache.get = AsyncMock(return_value=None)
    mock_cache.set = AsyncMock(return_value=True)
    
    mock_llm = Mock()
    mock_llm.generate_response = AsyncMock(return_value="Test response")
    
    retrieval_agent = RetrievalAgent(mock_crawler, mock_cache, mock_llm)
    
    result = await retrieval_agent.retrieve("consumer complaint procedure")
    
    assert "context" in result
    assert "citations" in result

@pytest.mark.asyncio
async def test_authority_agent():
    """Test authority agent"""
    mock_repo = Mock()
    mock_repo.search = AsyncMock(return_value=([Mock(
        name="Test Authority",
        type="consumer",
        state="Tamil Nadu",
        district="Chennai",
        address="123 Test Street",
        phone="1234567890"
    )], 1))
    
    authority_agent = AuthorityAgent(mock_repo)
    
    result = await authority_agent.find(
        state="Tamil Nadu",
        district="Chennai",
        authority_type="consumer"
    )
    
    assert "authorities" in result
    assert "formatted_response" in result
    assert len(result["authorities"]) > 0

@pytest.mark.asyncio
async def test_complaint_agent(mock_llm_service):
    """Test complaint agent"""
    complaint_agent = ComplaintAgent(mock_llm_service)
    
    result = await complaint_agent.draft(
        complaint_type="consumer_complaint",
        details={
            "name": "Test User",
            "product": "Test Product",
            "issue": "Test Issue"
        }
    )
    
    assert "draft" in result
    assert "citations" in result

@pytest.mark.asyncio
async def test_orchestrator_agent(
    intent_agent,
    mock_llm_service,
    mock_translation_service
):
    """Test orchestrator agent"""
    # Mock retrieval agent
    mock_retrieval = Mock()
    mock_retrieval.retrieve = AsyncMock(return_value={
        "context": "Test legal context",
        "citations": [{"source": "Test Source"}]
    })
    
    # Mock authority agent
    mock_authority = Mock()
    mock_authority.find = AsyncMock(return_value={
        "authorities": [{"name": "Test Authority"}],
        "formatted_response": "Test authority response"
    })
    
    # Mock complaint agent
    mock_complaint = Mock()
    mock_complaint.draft = AsyncMock(return_value={
        "draft": "Test complaint draft",
        "citations": []
    })
    
    # Mock response agent
    mock_response = Mock()
    mock_response.generate = AsyncMock(return_value="Test response")
    mock_response.format_response = AsyncMock(return_value="Formatted test response")
    
    orchestrator = OrchestratorAgent(
        intent_agent=intent_agent,
        retrieval_agent=mock_retrieval,
        authority_agent=mock_authority,
        complaint_agent=mock_complaint,
        response_agent=mock_response,
        llm_service=mock_llm_service,
        translation_service=mock_translation_service
    )
    
    result = await orchestrator.process(
        user_input="What is consumer rights?",
        user_id="test-user-id",
        language="en"
    )
    
    assert "response" in result
    assert "citations" in result
    assert "intent" in result