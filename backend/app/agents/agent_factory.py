"""Factory for creating agent instances"""
from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.orchestrator import OrchestratorAgent
from app.agents.intent_agent import IntentAgent
from app.agents.retrieval_agent import RetrievalAgent
from app.agents.authority_agent import AuthorityAgent
from app.agents.complaint_agent import ComplaintAgent
from app.agents.response_agent import ResponseAgent
from app.services.llm_service import LLMService
from app.services.translation_service import TranslationService
from app.services.crawler_service import CrawlerService
from app.services.cache_service import CacheService
from app.repositories.authority_repository import AuthorityRepository
from app.database.database import get_session

# Service factories - use the initialized instances from app.state
def get_llm_service(request: Request) -> LLMService:
    """Dependency for LLM service - uses the pre-initialized instance"""
    return request.app.state.llm_service

def get_translation_service(request: Request) -> TranslationService:
    """Dependency for translation service - uses the pre-initialized instance"""
    return request.app.state.translation_service

def get_crawler_service() -> CrawlerService:
    """Dependency for crawler service"""
    return CrawlerService()

def get_cache_service(request: Request) -> CacheService:
    """Dependency for cache service - uses the pre-initialized instance"""
    return request.app.state.cache_service

# Repository factories
async def get_authority_repository(
    session: AsyncSession = Depends(get_session)
) -> AuthorityRepository:
    """Dependency for authority repository"""
    return AuthorityRepository(session)

# Agent factories
async def get_intent_agent(
    llm_service: LLMService = Depends(get_llm_service)
) -> IntentAgent:
    """Dependency for intent agent"""
    return IntentAgent(llm_service)

async def get_retrieval_agent(
    crawler_service: CrawlerService = Depends(get_crawler_service),
    cache_service: CacheService = Depends(get_cache_service),
    llm_service: LLMService = Depends(get_llm_service)
) -> RetrievalAgent:
    """Dependency for retrieval agent"""
    return RetrievalAgent(crawler_service, cache_service, llm_service)

async def get_authority_agent(
    authority_repository: AuthorityRepository = Depends(get_authority_repository)
) -> AuthorityAgent:
    """Dependency for authority agent"""
    return AuthorityAgent(authority_repository)

async def get_complaint_agent(
    llm_service: LLMService = Depends(get_llm_service)
) -> ComplaintAgent:
    """Dependency for complaint agent"""
    return ComplaintAgent(llm_service)

async def get_response_agent(
    llm_service: LLMService = Depends(get_llm_service),
    translation_service: TranslationService = Depends(get_translation_service)
) -> ResponseAgent:
    """Dependency for response agent"""
    return ResponseAgent(llm_service, translation_service)

async def get_orchestrator(
    intent_agent: IntentAgent = Depends(get_intent_agent),
    retrieval_agent: RetrievalAgent = Depends(get_retrieval_agent),
    authority_agent: AuthorityAgent = Depends(get_authority_agent),
    complaint_agent: ComplaintAgent = Depends(get_complaint_agent),
    response_agent: ResponseAgent = Depends(get_response_agent),
    llm_service: LLMService = Depends(get_llm_service),
    translation_service: TranslationService = Depends(get_translation_service)
) -> OrchestratorAgent:
    """Dependency for orchestrator agent"""
    return OrchestratorAgent(
        intent_agent=intent_agent,
        retrieval_agent=retrieval_agent,
        authority_agent=authority_agent,
        complaint_agent=complaint_agent,
        response_agent=response_agent,
        llm_service=llm_service,
        translation_service=translation_service
    )