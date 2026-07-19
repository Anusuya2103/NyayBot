"""
LLM Factory — provider registry, selection, and fallback chain.

Architecture:
  ┌─────────────────────────────────────────────────────────────────┐
  │                        LLMFactory                                │
  ├─────────────────────────────────────────────────────────────────┤
  │  + get_provider(name) → LLMProvider                             │
  │  + get_default() → LLMProvider                                  │
  │  + register(name, provider)                                     │
  │  + fallback_chain: [primary, secondary, mock]                   │
  └─────────────────────────────────────────────────────────────────┘

Usage:
    factory = LLMFactory()
    provider = factory.get_default()
    response = await provider.generate(prompt, system_prompt)
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional, Type

from app.config.config import get_settings
from app.services.llm.base import (
    LLMProvider,
    LLMResponse,
    ProviderHealth,
    ProviderCapabilities,
    MockLLMProvider,
)

logger = logging.getLogger(__name__)


class LLMFactory:
    """
    Factory for creating and managing LLM providers.

    The factory:
    1. Reads settings.LLM_TYPE to determine the primary provider.
    2. Registers all available providers.
    3. Provides fallback chain if primary fails.
    4. Exposes health checks for all providers.
    """

    # Provider registry: name → provider class
    _REGISTRY: Dict[str, Type[LLMProvider]] = {}

    # Fallback order (tried in order if primary fails)
    FALLBACK_ORDER = ["ollama", "nvidia", "mock"]

    def __init__(self) -> None:
        self._settings = get_settings()
        self._providers: Dict[str, LLMProvider] = {}
        self._initialised = False

        # Register built-in providers
        self._register_builtin_providers()

    def _register_builtin_providers(self) -> None:
        """Register all available provider classes."""
        # Import here to avoid circular imports
        from app.services.llm.ollama import OllamaProvider
        from app.services.llm.nvidia import NvidiaNIMProvider

        self._REGISTRY["ollama"] = OllamaProvider
        self._REGISTRY["nvidia"] = NvidiaNIMProvider
        self._REGISTRY["mock"] = MockLLMProvider

        # Future providers (uncomment when implemented):
        # self._REGISTRY["openai"] = OpenAIProvider
        # self._REGISTRY["gemini"] = GeminiProvider
        # self._REGISTRY["claude"] = ClaudeProvider

    async def initialise(self) -> None:
        """Initialise all registered providers. Idempotent."""
        if self._initialised:
            return

        primary = self._settings.LLM_TYPE

        # Create provider instances
        for name, provider_cls in self._REGISTRY.items():
            try:
                provider = provider_cls()
                self._providers[name] = provider
                logger.debug("Registered LLM provider: %s", name)
            except Exception as exc:
                logger.warning("Failed to register provider '%s': %s", name, exc)

        # Validate primary provider exists
        if primary not in self._providers:
            logger.warning(
                "Primary provider '%s' not available, falling back to 'mock'",
                primary,
            )
            primary = "mock"

        # Run health checks
        for name, provider in self._providers.items():
            try:
                health = await provider.health_check()
                logger.info(
                    "LLM provider %s: healthy=%s, latency=%.1fms, model=%s",
                    name, health.healthy, health.latency_ms, health.model,
                )
            except Exception as exc:
                logger.warning("Health check failed for LLM provider %s: %s", name, exc)

        self._initialised = True
        logger.info("LLMFactory initialised (primary=%s, providers=%d)", primary, len(self._providers))

    async def shutdown(self) -> None:
        """Close all provider sessions."""
        for provider in self._providers.values():
            try:
                await provider.close()
            except Exception as exc:
                logger.warning("Error closing provider: %s", exc)
        logger.info("LLMFactory shut down")

    def get_provider(self, name: str) -> LLMProvider:
        """
        Get a specific provider by name.

        Raises:
            ValueError: If provider not found.
        """
        self._ensure_initialised()
        provider = self._providers.get(name)
        if provider is None:
            raise ValueError(f"LLM provider '{name}' not found. Available: {list(self._providers.keys())}")
        return provider

    def get_default(self) -> LLMProvider:
        """Get the primary provider configured in settings."""
        self._ensure_initialised()
        primary = self._settings.LLM_TYPE
        if primary not in self._providers:
            logger.warning("Primary provider '%s' not available, using mock", primary)
            return self._providers.get("mock", MockLLMProvider())
        return self._providers[primary]

    def get_fallback_chain(self) -> List[LLMProvider]:
        """
        Get the fallback chain starting from the primary provider.

        Returns providers in priority order, excluding any that failed to initialise.
        """
        self._ensure_initialised()
        primary = self._settings.LLM_TYPE
        chain = [primary] + [p for p in self.FALLBACK_ORDER if p != primary]
        return [self._providers[name] for name in chain if name in self._providers]

    async def get_status(self) -> Dict[str, Any]:
        """Get health status of all providers."""
        self._ensure_initialised()
        providers_status = []
        for name, provider in self._providers.items():
            try:
                health = await provider.health_check()
                providers_status.append({
                    "name": name,
                    "status": "healthy" if health.healthy else "unhealthy",
                    "model": health.model,
                    "latency_ms": health.latency_ms,
                    "capabilities": health.capabilities,
                    "error": health.error,
                })
            except Exception as exc:
                providers_status.append({
                    "name": name,
                    "status": "error",
                    "error": str(exc),
                })

        return {
            "primary_provider": self._settings.LLM_TYPE,
            "fallback_chain": self.FALLBACK_ORDER,
            "providers": providers_status,
        }

    def _ensure_initialised(self) -> None:
        """Ensure factory is initialised. Raises if not."""
        if not self._initialised:
            raise RuntimeError("LLMFactory not initialised. Call initialise() first.")


# ──────────────────────────────────────────────────────────────────────
#  Singleton instance
# ──────────────────────────────────────────────────────────────────────

_factory: Optional[LLMFactory] = None


def get_llm_factory() -> LLMFactory:
    """Get the global LLMFactory singleton."""
    global _factory
    if _factory is None:
        _factory = LLMFactory()
    return _factory


async def shutdown_llm_factory() -> None:
    """Shutdown the global LLMFactory singleton."""
    global _factory
    if _factory is not None:
        await _factory.shutdown()
        _factory = None