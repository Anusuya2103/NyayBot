from typing import Dict, Any, List, Optional
import logging

from app.services.llm_service import LLMService
from app.services.translation_service import TranslationService

logger = logging.getLogger(__name__)


class ResponseAgent:
    """
    Agent responsible for generating and formatting responses.
    
    Uses LLMService facade instead of calling providers directly.
    The LLMService delegates to LLMFactory, which selects the provider
    based on settings.LLM_TYPE.
    """
    
    def __init__(
        self,
        llm_service: LLMService,
        translation_service: TranslationService
    ):
        self.llm_service = llm_service
        self.translation_service = translation_service
    
    async def generate(
        self,
        user_input: str,
        context: str,
        citations: List[Dict[str, str]],
        language: str = "en"
    ) -> str:
        """
        Generate response using LLM with context.
        
        All LLM calls go through LLMService → LLMFactory → Provider.
        No direct provider calls.
        """
        if not context:
            return (
                "I cannot find sufficient verified information to answer your question. "
                "Please try rephrasing or ask about a different topic."
            )
        
        response = await self.llm_service.generate_with_context(
            user_query=user_input,
            context=context,
            citations=citations,
            language=language,
        )
        
        return response
    
    async def format_response(
        self,
        response: str,
        language: str = "en",
        citations: List[Dict[str, str]] = None,
        authorities: List[Dict[str, Any]] = None,
        user_input: str = None
    ) -> str:
        """Format the final response with beautiful formatting (no Markdown)"""
        
        # Clean up the response
        formatted = response.strip()
        
        # If response is too short or generic, enhance it
        if len(formatted) < 50:
            formatted = await self._enhance_response(formatted, user_input, language)
        
        # Add beautiful formatting (NO MARKDOWN)
        formatted = self._add_beautiful_formatting(formatted, citations, authorities, language)
        
        return formatted
    
    def _add_beautiful_formatting(
        self,
        response: str,
        citations: List[Dict[str, str]] = None,
        authorities: List[Dict[str, Any]] = None,
        language: str = "en"
    ) -> str:
        """Add beautiful emojis and formatting to the response (NO MARKDOWN)"""
        
        # Split into paragraphs
        paragraphs = response.split('\n\n')
        formatted_parts = []
        
        for i, para in enumerate(paragraphs):
            para = para.strip()
            if not para:
                continue
            
            # Add emojis to key sections (NO STARS)
            if i == 0:
                # First paragraph - add thinking emoji
                para = f"💭 {para}"
            
            elif para.startswith(('Based on', 'According to', 'Under the')):
                para = f"⚖️ {para}"
            
            elif para.startswith(('You can', 'You should', 'Here are', 'Steps:')):
                para = f"📋 {para}"
            
            elif para.startswith(('Important', 'Note:', 'Please note')):
                para = f"⚠️ {para}"
            
            elif para.startswith(('Your rights', 'You have the right')):
                para = f"✅ {para}"
            
            elif para.startswith(('Contact', 'Reach out', 'Visit')):
                para = f"📞 {para}"
            
            formatted_parts.append(para)
        
        formatted = '\n\n'.join(formatted_parts)
        
        # Add citations section (NO MARKDOWN)
        if citations:
            formatted += self._format_citations(citations, language)
        
        # Add authorities section (NO MARKDOWN)
        if authorities:
            formatted += self._format_authorities(authorities, language)
        
        # Add disclaimer (NO MARKDOWN)
        formatted += self._format_disclaimer(language)
        
        return formatted
    
    def _format_citations(self, citations: List[Dict[str, str]], language: str) -> str:
        """Format citations beautifully (NO MARKDOWN)"""
        
        if not citations:
            return ""
        
        header = "📚 Sources:" if language == "en" else "📚 ஆதாரங்கள்:"
        
        formatted = f"\n\n{header}\n"
        for i, cit in enumerate(citations, 1):
            source = cit.get("source", cit.get("act", "Legal Document"))
            section = cit.get("section", "")
            
            if section:
                formatted += f"\n{i}. {source} - {section}"
            else:
                formatted += f"\n{i}. {source}"
        
        return formatted
    
    def _format_authorities(self, authorities: List[Dict[str, Any]], language: str) -> str:
        """Format authorities beautifully (NO MARKDOWN)"""
        
        if not authorities:
            return ""
        
        header = "🏛️ Relevant Authorities:" if language == "en" else "🏛️ தொடர்புடைய அதிகாரிகள்:"
        
        formatted = f"\n\n{header}\n"
        for i, auth in enumerate(authorities[:3], 1):
            name = auth.get('name', '')
            address = auth.get('address', '')
            phone = auth.get('phone', '')
            
            formatted += f"\n{i}. {name}"
            if address:
                formatted += f"\n   📍 {address}"
            if phone:
                formatted += f"\n   📞 {phone}"
        
        return formatted
    
    def _format_disclaimer(self, language: str) -> str:
        """Format disclaimer beautifully (NO MARKDOWN)"""
        
        if language == "ta":
            return """

⚠️ Important: This information is not legal advice. Please consult a lawyer for your specific situation.

🤖 NyayBot - Your Legal Assistant"""
        else:
            return """

⚠️ Important: This information is for educational purposes only. Please consult a qualified legal professional for specific legal advice.

🤖 NyayBot - Your Legal Assistant"""
    
    async def _enhance_response(self, response: str, user_input: str, language: str) -> str:
        """Enhance short responses with more detail (NO MARKDOWN)"""
        
        if "I cannot find" in response:
            return """I couldn't find specific legal information about your question. Let me help you get better results!

Tips for better answers:
1. Describe your situation - Tell me what happened in simple words
2. Mention the law - Consumer Act, RTI, Labour Law, etc.
3. Tell me your state - Different states have different rules

Example: "I bought a phone online and it stopped working after 2 days. I live in Chennai."

I'm here to help! Just give me more details about your situation. ⚖️"""
        
        return response