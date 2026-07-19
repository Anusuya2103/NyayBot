"""NVIDIA NIM LLM provider implementation."""

from __future__ import annotations

import logging
from typing import Any, AsyncGenerator, Optional

import aiohttp

from app.services.llm.base import (
    LLMProvider,
    LLMResponse,
    ProviderCapabilities,
    ProviderHealth,
    _retry_with_backoff,
)
from app.config.config import get_settings

logger = logging.getLogger(__name__)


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
                    return ProviderHealth(
                        name=self.name, healthy=False, latency_ms=0,
                        model=self.default_model, error=f"HTTP {resp.status}"
                    )
                data = await resp.json()
                models = [m.get("id", "") for m in data.get("data", [])]
                latency = (time.monotonic() - start) * 1000
                return ProviderHealth(
                    name=self.name, healthy=True, latency_ms=latency,
                    model=self.default_model, capabilities=self.capabilities.__dict__,
                )
        except Exception as exc:
            return ProviderHealth(
                name=self.name, healthy=False, latency_ms=0,
                model=self.default_model, error=str(exc)
            )