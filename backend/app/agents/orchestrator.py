from typing import Dict, Any, List, Optional
import logging
from uuid import UUID

from app.agents.intent_agent import IntentAgent
from app.agents.retrieval_agent import RetrievalAgent
from app.agents.authority_agent import AuthorityAgent
from app.agents.complaint_agent import ComplaintAgent
from app.agents.response_agent import ResponseAgent
from app.services.llm_service import LLMService
from app.services.translation_service import TranslationService

logger = logging.getLogger(__name__)

class OrchestratorAgent:
    """Main orchestrator agent that coordinates the workflow"""
    
    def __init__(
        self,
        intent_agent: IntentAgent,
        retrieval_agent: RetrievalAgent,
        authority_agent: AuthorityAgent,
        complaint_agent: ComplaintAgent,
        response_agent: ResponseAgent,
        llm_service: LLMService,
        translation_service: TranslationService
    ):
        self.intent_agent = intent_agent
        self.retrieval_agent = retrieval_agent
        self.authority_agent = authority_agent
        self.complaint_agent = complaint_agent
        self.response_agent = response_agent
        self.llm_service = llm_service
        self.translation_service = translation_service
    
    async def process(
        self,
        user_input: str,
        user_id: UUID,
        language: str = "en",
        session_id: Optional[UUID] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Process user input through the multi-agent system"""
        
        try:
            # Step 1: Detect and translate input language if needed
            detected_lang = self.translation_service.detect_language(user_input)
            if detected_lang != language and detected_lang == "ta":
                # Translate Tamil input to English for processing
                translated_input = await self.translation_service.translate(
                    user_input, "ta", "en"
                )
                processing_input = translated_input
            else:
                processing_input = user_input
            
            # Step 2: Classify intent
            intent_result = await self.intent_agent.classify(processing_input)
            primary_intent = intent_result.get("primary_intent")
            entities = intent_result.get("entities", {})
            
            logger.info(f"Intent classified: {primary_intent}")
            
            # Step 3: Route to appropriate agent based on intent
            response_data = {}
            citations = []
            authorities = []
            
            if primary_intent in ["legal_explanation", "procedure_guidance"]:
                # Retrieve legal information
                retrieved = await self.retrieval_agent.retrieve(
                    query=processing_input,
                    language=language
                )
                
                if retrieved.get("context"):
                    # Generate response with context
                    response = await self.response_agent.generate(
                        user_input=processing_input,
                        context=retrieved["context"],
                        citations=retrieved.get("citations", []),
                        language=language
                    )
                    response_data["response"] = response
                    citations = retrieved.get("citations", [])
                else:
                    response_data["response"] = "I cannot find sufficient verified information to answer your question."
            
            elif primary_intent in ["complaint_drafting", "fir_guidance"]:
                # Draft complaint or provide FIR guidance
                draft_result = await self.complaint_agent.draft(
                    complaint_type=primary_intent,
                    details=entities,
                    language=language
                )
                response_data["response"] = draft_result.get("draft")
                citations = draft_result.get("citations", [])
            
            elif primary_intent in ["authority_finder", "office_locator"]:
                # Find authorities
                authority_result = await self.authority_agent.find(
                    state=entities.get("state"),
                    district=entities.get("district"),
                    authority_type=entities.get("authority_type"),
                    query=processing_input
                )
                authorities = authority_result.get("authorities", [])
                response_data["response"] = authority_result.get("formatted_response")
            
            else:
                # General query or fallback
                response_data["response"] = "I understand you have a legal question. Could you please provide more details?"
            
            # Step 4: Format response for user
            final_response = await self.response_agent.format_response(
                response_data["response"],
                language=language,
                citations=citations,
                authorities=authorities,
                user_input=user_input
            )
            
            # Step 5: Translate response if needed
            if detected_lang == "ta" and language == "en":
                final_response = await self.translation_service.translate(
                    final_response, "en", "ta"
                )
            
            # Step 6: Build final output
            result = {
                "response": final_response,
                "citations": citations,
                "authorities": authorities,
                "intent": primary_intent,
                "language": language,
                "session_id": session_id
            }
            
            logger.info(f"Response generated for user {user_id}")
            return result
            
        except Exception as e:
            logger.error(f"Orchestrator error: {str(e)}", exc_info=True)
            return {
                "response": "I'm sorry, I encountered an error processing your request. Please try again.",
                "error": str(e)
            }