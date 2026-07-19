"""Ollama LLM provider implementation."""

from __future__ import annotations

import logging
from typing import Any, AsyncGenerator, Optional

from app.services.llm.base import LLMProvider, LLMResponse, ProviderCapabilities, ProviderHealth
from app.config.config import get_settings

logger = logging.getLogger(__name__)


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


# Import at the bottom to avoid circular imports
import aiohttp
from app.services.llm.base import _retry_with_backoff