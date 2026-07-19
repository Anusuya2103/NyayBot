"""
Base LLM provider abstraction for NyayBot.

Architecture:
  ┌─────────────────────────────────────────────────────────────────┐
  │                    LLMFactory (Singleton)                        │
  ├─────────────────────────────────────────────────────────────────┤
  │  Config (settings.LLM_TYPE) → Provider selection                │
  │  Registry (provider_name → LLMProvider)                         │
  │  Fallback chain (primary → secondary → mock)                    │
  └─────────────────────────────────────────────────────────────────┘
           │
           ▼
  ┌─────────────────────────────────────────────────────────────────┐
  │              LLMProvider (Abstract Base Class)                   │
  ├─────────────────────────────────────────────────────────────────┤
  │  + name: str                                                    │
  │  + capabilities: Dict[str, bool]                                │
  │  + generate(prompt, system_prompt, temperature, max_tokens)     │
  │  + stream(prompt, system_prompt, temperature, max_tokens)       │
  │  + health_check() → ProviderHealth                              │
  └─────────────────────────────────────────────────────────────────┘
           ▲
           │
    ┌──────┴──────┐
    │             │
┌─────────────┐ ┌──────────────┐
│OllamaProvider│ │NvidiaNIMProvider│
│(local)      │ │(cloud)        │
└─────────────┘ └──────────────┘

Future providers (one class each):
  - OpenAIProvider
  - GeminiProvider
  - ClaudeProvider
"""

from __future__ import annotations

import asyncio
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, AsyncGenerator, Dict, List, Optional

import aiohttp

from app.config.config import get_settings

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────
#  Data classes
# ──────────────────────────────────────────────────────────────────────


@dataclass
class LLMResponse:
    """Standardized LLM response."""
    content: str
    model: str
    provider: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    processing_time: float = 0.0
    cached: bool = False
    error: Optional[str] = None


@dataclass
class ProviderHealth:
    """Health status of an LLM provider."""
    name: str
    healthy: bool
    latency_ms: float
    model: str
    capabilities: Dict[str, bool] = field(default_factory=dict)
    error: Optional[str] = None


@dataclass
class ProviderCapabilities:
    """Capability flags for a provider."""
    supports_streaming: bool = False
    supports_function_calling: bool = False
    supports_vision: bool = False
    supports_json_mode: bool = False
    max_context_length: int = 4096
    max_output_tokens: int = 2048


# ──────────────────────────────────────────────────────────────────────
#  Abstract base provider
# ──────────────────────────────────────────────────────────────────────


class LLMProvider(ABC):
    """
    Abstract base class for all LLM providers.

    Every provider must implement:
      - name (property)
      - capabilities (property)
      - generate() — single completion
      - health_check()

    Optional overrides:
      - stream() — streaming completion
      - _do_generate() — provider-specific implementation
    """

    def __init__(self) -> None:
        self._session: Optional[aiohttp.ClientSession] = None
        self._settings = get_settings()

    # ── Properties ──────────────────────────────────────────────────

    @property
    @abstractmethod
    def name(self) -> str:
        """Provider name (e.g. 'ollama', 'nvidia', 'openai')."""
        ...

    @property
    @abstractmethod
    def capabilities(self) -> ProviderCapabilities:
        """Provider capabilities."""
        ...

    # ── Lifecycle ───────────────────────────────────────────────────

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(total=self._settings.TRANSLATION_TIMEOUT_SECONDS)
            self._session = aiohttp.ClientSession(timeout=timeout)
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    # ── Public API ──────────────────────────────────────────────────

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: int = 2048,
        model: Optional[str] = None,
        **kwargs: Any,
    ) -> LLMResponse:
        """
        Generate a single completion.

        Args:
            prompt: User prompt.
            system_prompt: Optional system prompt.
            temperature: Sampling temperature (0.0-1.0).
            max_tokens: Maximum tokens to generate.
            model: Model override.
            **kwargs: Provider-specific options.

        Returns:
            LLMResponse with generated content.
        """
        start = time.monotonic()
        try:
            response = await self._do_generate(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=temperature,
                max_tokens=max_tokens,
                model=model or self._get_default_model(),
                **kwargs,
            )
            response.processing_time = time.monotonic() - start
            return response
        except Exception as exc:
            logger.error("LLM provider '%s' generate failed: %s", self.name, exc)
            return LLMResponse(
                content="",
                model=model or self._get_default_model(),
                provider=self.name,
                processing_time=time.monotonic() - start,
                error=str(exc),
            )

    async def stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: int = 2048,
        model: Optional[str] = None,
        **kwargs: Any,
    ) -> AsyncGenerator[str, None]:
        """
        Stream completion token by token.

        Yields:
            str: Individual tokens or chunks.
        """
        if not self.capabilities.supports_streaming:
            # Fallback to non-streaming
            response = await self.generate(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=temperature,
                max_tokens=max_tokens,
                model=model,
                **kwargs,
            )
            yield response.content
            return

        async for chunk in self._do_stream(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            model=model or self._get_default_model(),
            **kwargs,
        ):
            yield chunk

    @abstractmethod
    async def _do_generate(
        self,
        prompt: str,
        system_prompt: Optional[str],
        temperature: float,
        max_tokens: int,
        model: str,
        **kwargs: Any,
    ) -> LLMResponse:
        """Provider-specific generation logic."""
        ...

    async def _do_stream(
        self,
        prompt: str,
        system_prompt: Optional[str],
        temperature: float,
        max_tokens: int,
        model: str,
        **kwargs: Any,
    ) -> AsyncGenerator[str, None]:
        """
        Provider-specific streaming logic.
        Override in subclasses that support streaming.
        """
        # Default: generate full response, yield as single chunk
        response = await self._do_generate(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            model=model,
            **kwargs,
        )
        yield response.content

    @abstractmethod
    async def health_check(self) -> ProviderHealth:
        """Check provider health."""
        ...

    # ── Helpers ─────────────────────────────────────────────────────

    @abstractmethod
    def _get_default_model(self) -> str:
        """Get the default model for this provider."""
        ...


# ──────────────────────────────────────────────────────────────────────
#  Retry helper
# ──────────────────────────────────────────────────────────────────────


async def _retry_with_backoff(
    coro_factory,
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 10.0,
) -> Any:
    """Execute coroutine with exponential backoff + jitter."""
    last_exc = None
    for attempt in range(max_retries + 1):
        try:
            return await coro_factory()
        except Exception as exc:
            last_exc = exc
            if attempt < max_retries:
                delay = min(base_delay * (2 ** attempt) + __import__('random').uniform(0, 0.5), max_delay)
                logger.warning("Retry %d/%d: %s (waiting %.1fs)", attempt + 1, max_retries, exc, delay)
                await asyncio.sleep(delay)
    raise last_exc  # type: ignore


# ══════════════════════════════════════════════════════════════════════
#  Provider implementations
# ══════════════════════════════════════════════════════════════════════


# ── 1. Ollama Provider ──────────────────────────────────────────────


class OllamaProvider(LLMProvider):
    """Ollama local LLM provider."""

    def __init__(self) -> None:
        super().__init__()
        settings = get_settings()
        self.base_url = settings.OLLAMA_URL
        self.default_model = settings.OLLAMA_MODEL
        self._capabilities = ProviderCapabilities(
            supports_streaming=True,
            max_context_length=8192,
            max_output_tokens=4096,
        )

    @property
    def name(self) -> str:
        return "ollama"

    @property
    def capabilities(self) -> ProviderCapabilities:
        return self._capabilities

    def _get_default_model(self) -> str:
        return self.default_model

    async def _do_generate(
        self,
        prompt: str,
        system_prompt: Optional[str],
        temperature: float,
        max_tokens: int,
        model: str,
        **kwargs: Any,
    ) -> LLMResponse:
        session = await self._get_session()
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }

        async def _call() -> LLMResponse:
            async with session.post(
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=60),
            ) as resp:
                if resp.status != 200:
                    text = await resp.text()
                    raise RuntimeError(f"Ollama error {resp.status}: {text[:200]}")
                data = await resp.json()
                content = data["message"]["content"]
                return LLMResponse(
                    content=content,
                    model=model,
                    provider=self.name,
                    prompt_tokens=data.get("prompt_eval_count", 0),
                    completion_tokens=data.get("eval_count", 0),
                    total_tokens=data.get("prompt_eval_count", 0) + data.get("eval_count", 0),
                )

        return await _retry_with_backoff(_call)

    async def _do_stream(
        self,
        prompt: str,
        system_prompt: Optional[str],
        temperature: float,
        max_tokens: int,
        model: str,
        **kwargs: Any,
    ) -> AsyncGenerator[str, None]:
        session = await self._get_session()
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }

        async with session.post(
            f"{self.base_url}/api/chat",
            json=payload,
            timeout=aiohttp.ClientTimeout(total=60),
        ) as resp:
            if resp.status != 200:
                text = await resp.text()
                raise RuntimeError(f"Ollama stream error {resp.status}: {text[:200]}")
            async for line in resp.content:
                line = line.decode("utf-8").strip()
                if not line or line == "data: [DONE]":
                    continue
                if line.startswith("data: "):
                    line = line[6:]
                try:
                    import json
                    chunk = json.loads(line)
                    if "message" in chunk and "content" in chunk["message"]:
                        yield chunk["message"]["content"]
                except json.JSONDecodeError:
                    continue

    async def health_check(self) -> ProviderHealth:
        try:
            start = time.monotonic()
            session = await self._get_session()
            async with session.get(f"{self.base_url}/api/tags", timeout=aiohttp.ClientTimeout(total=5)) as resp:
                if resp.status != 200:
                    return ProviderHealth(name=self.name, healthy=False, latency_ms=0, model=self.default_model, error=f"HTTP {resp.status}")
                data = await resp.json()
                models = [m["name"] for m in data.get("models", [])]
                latency = (time.monotonic() - start) * 1000
                return ProviderHealth(
                    name=self.name, healthy=True, latency_ms=latency,
                    model=self.default_model, capabilities=self.capabilities.__dict__,
                )
        except Exception as exc:
            return ProviderHealth(name=self.name, healthy=False, latency_ms=0, model=self.default_model, error=str(exc))


# ── 2. NVIDIA NIM Provider ─────────────────────────────────────────


class NvidiaNIMProvider(LLMProvider):
    """NVIDIA NIM (NVIDIA AI Foundation) provider."""

    def __init__(self) -> None:
        super().__init__()
        settings = get_settings()
        self.base_url = settings.NVIDIA_NIM_URL
        self.api_key = settings.NVIDIA_API_KEY
        self.default_model = settings.MODEL_NAME
        self._capabilities = ProviderCapabilities(
            supports_streaming=True,
            supports_function_calling=True,
            supports_json_mode=True,
            max_context_length=32768,
            max_output_tokens=4096,
        )

    @property
    def name(self) -> str:
        return "nvidia"

    @property
    def capabilities(self) -> ProviderCapabilities:
        return self._capabilities

    def _get_default_model(self) -> str:
        return self.default_model

    async def _do_generate(
        self,
        prompt: str,
        system_prompt: Optional[str],
        temperature: float,
        max_tokens: int,
        model: str,
        **kwargs: Any,
    ) -> LLMResponse:
        session = await self._get_session()
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        async def _call() -> LLMResponse:
            async with session.post(
                f"{self.base_url}/chat/completions",
                json=payload,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=60),
            ) as resp:
                if resp.status != 200:
                    text = await resp.text()
                    raise RuntimeError(f"NVIDIA NIM error {resp.status}: {text[:200]}")
                data = await resp.json()
                choice = data["choices"][0]["message"]["content"]
                usage = data.get("usage", {})
                return LLMResponse(
                    content=choice,
                    model=data.get("model", model),
                    provider=self.name,
                    prompt_tokens=usage.get("prompt_tokens", 0),
                    completion_tokens=usage.get("completion_tokens", 0),
                    total_tokens=usage.get("total_tokens", 0),
                )

        return await _retry_with_backoff(_call)

    async def _do_stream(
        self,
        prompt: str,
        system_prompt: Optional[str],
        temperature: float,
        max_tokens: int,
        model: str,
        **kwargs: Any,
    ) -> AsyncGenerator[str, None]:
        session = await self._get_session()
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        async with session.post(
            f"{self.base_url}/chat/completions",
            json=payload,
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=60),
        ) as resp:
            if resp.status != 200:
                text = await resp.text()
                raise RuntimeError(f"NVIDIA NIM stream error {resp.status}: {text[:200]}")
            async for line in resp.content:
                line = line.decode("utf-8").strip()
                if not line or line == "data: [DONE]":
                    continue
                if line.startswith("data: "):
                    line = line[6:]
                try:
                    import json
                    chunk = json.loads(line)
                    if "choices" in chunk and chunk["choices"]:
                        delta = chunk["choices"][0].get("delta", {})
                        if "content" in delta:
                            yield delta["content"]
                except json.JSONDecodeError:
                    continue

    async def health_check(self) -> ProviderHealth:
        try:
            start = time.monotonic()
            session = await self._get_session()
            headers = {"Authorization": f"Bearer {self.api_key}"}
            async with session.get(
                f"{self.base_url}/models",
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=5),
            ) as resp:
                if resp.status != 200:
                    return ProviderHealth(name=self.name, healthy=False, latency_ms=0, model=self.default_model, error=f"HTTP {resp.status}")
                data = await resp.json()
                models = [m.get("id", "") for m in data.get("data", [])]
                latency = (time.monotonic() - start) * 1000
                return ProviderHealth(
                    name=self.name, healthy=True, latency_ms=latency,
                    model=self.default_model, capabilities=self.capabilities.__dict__,
                )
        except Exception as exc:
            return ProviderHealth(name=self.name, healthy=False, latency_ms=0, model=self.default_model, error=str(exc))


# ── 3. Mock Provider ────────────────────────────────────────────────


class MockLLMProvider(LLMProvider):
    """Mock LLM provider for testing."""

    def __init__(self) -> None:
        super().__init__()
        self._capabilities = ProviderCapabilities(
            supports_streaming=False,
            max_context_length=4096,
            max_output_tokens=1024,
        )

    @property
    def name(self) -> str:
        return "mock"

    @property
    def capabilities(self) -> ProviderCapabilities:
        return self._capabilities

    def _get_default_model(self) -> str:
        return "mock-model"

    async def _do_generate(
        self,
        prompt: str,
        system_prompt: Optional[str],
        temperature: float,
        max_tokens: int,
        model: str,
        **kwargs: Any,
    ) -> LLMResponse:
        await asyncio.sleep(0.1)
        return LLMResponse(
            content="[Mock response] I am a placeholder LLM. Configure a real provider (ollama, nvidia, openai, gemini, claude) for actual responses.",
            model=model,
            provider=self.name,
            prompt_tokens=len(prompt.split()),
            completion_tokens=10,
            total_tokens=len(prompt.split()) + 10,
        )

    async def health_check(self) -> ProviderHealth:
        return ProviderHealth(
            name=self.name, healthy=True, latency_ms=0,
            model=self._get_default_model(), capabilities=self.capabilities.__dict__,
        )