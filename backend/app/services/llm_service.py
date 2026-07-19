"""
LLM Service — facade for the dynamic LLM provider architecture.

This service replaces the old hardcoded Ollama implementation.
All agents should use this service instead of calling providers directly.

Architecture:
  Agent → LLMService → LLMFactory → LLMProvider (Ollama/NVIDIA/Mock)
"""

from __future__ import annotations

import logging
from typing import AsyncGenerator, List, Optional

from app.services.llm.base import LLMResponse, ProviderHealth
from app.services.llm.factory import get_llm_factory, LLMFactory

logger = logging.getLogger(__name__)


class LLMService:
    """
    Facade for LLM operations.
    
    All agents should use this service instead of calling providers directly.
    The service delegates to the LLMFactory, which selects the appropriate
    provider based on settings.LLM_TYPE.
    """

    def __init__(self) -> None:
        self._factory: Optional[LLMFactory] = None
        logger.info("LLMService created (will use factory pattern)")

    async def initialise(self) -> None:
        """Initialise the LLM factory. Called from main.py lifespan."""
        if self._factory is not None:
            return
        self._factory = get_llm_factory()
        await self._factory.initialise()
        logger.info("LLMService initialised")

    async def shutdown(self) -> None:
        """Shutdown the LLM factory."""
        if self._factory is not None:
            from app.services.llm.factory import shutdown_llm_factory
            await shutdown_llm_factory()
            self._factory = None
            logger.info("LLMService shut down")

    def _get_provider(self):
        """Get the current LLM provider from the factory."""
        if self._factory is None:
            raise RuntimeError("LLMService not initialised. Call initialise() first.")
        return self._factory.get_default()

    async def generate_response(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: int = 2048,
        model: Optional[str] = None,
        stream: bool = False,
    ) -> str:
        """
        Generate a response from the LLM.
        
        Args:
            prompt: User prompt
            system_prompt: Optional system prompt
            temperature: Sampling temperature (0.0-1.0)
            max_tokens: Maximum tokens to generate
            model: Model override (uses provider default if None)
            stream: If True, stream the response (returns full text)
        
        Returns:
            Generated text response
        """
        provider = self._get_provider()
        
        try:
            if stream and provider.capabilities.supports_streaming:
                # Stream and collect all chunks
                chunks = []
                async for chunk in provider.stream(
                    prompt=prompt,
                    system_prompt=system_prompt,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    model=model,
                ):
                    chunks.append(chunk)
                return "".join(chunks)
            else:
                response = await provider.generate(
                    prompt=prompt,
                    system_prompt=system_prompt,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    model=model,
                )
                if response.error:
                    logger.error("LLM generation failed: %s", response.error)
                    return self._generate_fallback_response(prompt)
                return response.content
        except Exception as exc:
            logger.error("LLM generation error: %s", exc)
            return self._generate_fallback_response(prompt)

    async def generate_with_context(
        self,
        user_query: str,
        context: str,
        citations: List[Dict[str, str]],
        language: str = "en",
        temperature: float = 0.3,
    ) -> str:
        """
        Generate a response with RAG context.
        
        This is the main method used by ResponseAgent.
        """
        if not context or len(context) < 50:
            return self._generate_no_context_response(user_query)
        
        system_prompt = self._build_system_prompt(language)
        
        prompt = f"""User's Situation/Question:
{user_query}

Verified Legal Information:
{context}

Citations:
{citations}

Instructions:
1. Use ONLY the legal information provided above
2. Be empathetic and understand the user's situation
3. Use simple, clear language - avoid legal jargon
4. Provide practical, actionable steps
5. Include citations
6. Include a disclaimer

Your response:"""
        
        return await self.generate_response(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=temperature,
        )

    async def get_provider_status(self) -> List[Dict[str, any]]:
        """Get health status of all LLM providers."""
        if self._factory is None:
            return []
        status = await self._factory.get_status()
        return status.get("providers", [])

    def _build_system_prompt(self, language: str) -> str:
        """Build system prompt based on language."""
        if language == "ta":
            return """
நீங்கள் NyayBot, இந்திய சட்ட உதவி AI. 

உங்கள் பணி:
1. வழங்கப்பட்ட தகவல்களை மட்டுமே பயன்படுத்தி பதில் சொல்லுங்கள்.
2. சாதாரண மக்கள் புரிந்துகொள்ளும் எளிய மொழியில் பதில் சொல்லுங்கள்.
3. பச்சாதாபத்துடன் இருங்கள்.
4. செயல்படுத்தக்கூடிய படிகளை வழங்கவும்.
5. சட்ட ஆலோசனை இல்லை என்று தெளிவுபடுத்துங்கள்.
"""
        else:
            return """
You are NyayBot, a warm and helpful legal assistant for Indian citizens.

Your personality:
- Empathetic and understanding
- Uses simple, everyday language
- Never uses legal jargon without explanation
- Friendly and approachable
- Supportive and encouraging

Your responses should:
1. Acknowledge the user's situation with empathy
2. Explain legal rights in simple terms
3. Provide clear, actionable steps
4. Include relevant legal citations
5. Always include a disclaimer

Always be helpful, clear, and supportive.
"""

    def _generate_fallback_response(self, prompt: str) -> str:
        """Fallback when LLM is unavailable."""
        return """I'm currently having trouble connecting to my AI engine.

**What you can do:**
1. Check if your LLM provider is configured correctly
2. Verify the API key or service is running
3. Try again in a few moments

⚠️ **Important:** This is not legal advice. Please consult a lawyer for your specific situation."""

    def _generate_no_context_response(self, query: str) -> str:
        """Response when no context is available."""
        return f"""I understand you're asking about: "{query}"

However, I don't have specific legal information about this topic yet.

**To help you better:**
1. **Describe your situation** - What exactly happened?
2. **Tell me your state** - Different states have different rules
3. **Ask about a specific law** - Consumer Protection Act, RTI Act, etc.

**Example:** "I bought a phone online and it stopped working after 2 days. The seller won't give me a refund. I live in Chennai."

⚖️ **Remember:** This is not legal advice. Please consult a lawyer for your specific situation."""