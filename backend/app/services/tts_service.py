"""
Text-to-Speech service for NyayBot.

Supports:
  - Sarvam AI TTS (primary)
  - OpenAI TTS (future)
  - Google TTS (future)
  - Mock TTS (testing)
"""

from __future__ import annotations

import asyncio
import base64
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

import aiohttp

from app.config.config import get_settings

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────
#  Data classes
# ──────────────────────────────────────────────────────────────────────


@dataclass
class TTSResult:
    """Result of a TTS operation."""
    audio_data: bytes
    format: str
    language: str
    provider: str
    processing_time: float
    cached: bool = False
    error: Optional[str] = None


# ──────────────────────────────────────────────────────────────────────
#  Abstract provider
# ──────────────────────────────────────────────────────────────────────


class TTSProvider(ABC):
    """Abstract base class for TTS providers."""

    def __init__(self) -> None:
        self._session: Optional[aiohttp.ClientSession] = None
        self._settings = get_settings()

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(total=30)
            self._session = aiohttp.ClientSession(timeout=timeout)
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    @abstractmethod
    async def synthesize(
        self,
        text: str,
        language: str = "en",
        voice: str = "default",
        speed: float = 1.0,
    ) -> TTSResult:
        """Synthesize speech from text."""
        ...

    @abstractmethod
    async def health_check(self) -> dict:
        """Check provider health."""
        ...


# ──────────────────────────────────────────────────────────────────────
#  Sarvam TTS Provider
# ──────────────────────────────────────────────────────────────────────


class SarvamTTSProvider(TTSProvider):
    """Sarvam AI Text-to-Speech provider."""

    def __init__(self) -> None:
        super().__init__()
        settings = get_settings()
        self.api_key = settings.SARVAM_API_KEY
        self.tts_url = settings.SARVAM_TTS_URL
        self.max_text_length = settings.SARVAM_MAX_TEXT_LENGTH

    @property
    def name(self) -> str:
        return "sarvam"

    async def synthesize(
        self,
        text: str,
        language: str = "en",
        voice: str = "default",
        speed: float = 1.0,
    ) -> TTSResult:
        if not self.api_key:
            raise RuntimeError("Sarvam API key not configured")

        if len(text) > self.max_text_length:
            text = text[:self.max_text_length]

        session = await self._get_session()
        payload = {
            "input": text,
            "target_language_code": language,
            "speaker": voice,
            "speed": speed,
        }
        headers = {
            "api-subscription-key": self.api_key,
            "Content-Type": "application/json",
        }

        start = time.monotonic()
        async with session.post(
            self.tts_url,
            json=payload,
            headers=headers,
        ) as resp:
            if resp.status != 200:
                text_error = await resp.text()
                raise RuntimeError(f"Sarvam TTS error {resp.status}: {text_error[:200]}")
            data = await resp.json()
            audio_base64 = data.get("audio_base64", "")
            if not audio_base64:
                raise RuntimeError("No audio data in response")
            audio_data = base64.b64decode(audio_base64)
            processing_time = time.monotonic() - start
            return TTSResult(
                audio_data=audio_data,
                format="mp3",
                language=language,
                provider=self.name,
                processing_time=processing_time,
            )

    async def health_check(self) -> dict:
        if not self.api_key:
            return {"name": self.name, "healthy": False, "error": "Not configured"}
        try:
            start = time.monotonic()
            await self.synthesize("Hello", "en")
            latency = (time.monotonic() - start) * 1000
            return {"name": self.name, "healthy": True, "latency_ms": latency}
        except Exception as exc:
            return {"name": self.name, "healthy": False, "error": str(exc)}


# ──────────────────────────────────────────────────────────────────────
#  Mock TTS Provider
# ──────────────────────────────────────────────────────────────────────


class MockTTSProvider(TTSProvider):
    """Mock TTS provider for testing."""

    @property
    def name(self) -> str:
        return "mock"

    async def synthesize(
        self,
        text: str,
        language: str = "en",
        voice: str = "default",
        speed: float = 1.0,
    ) -> TTSResult:
        await asyncio.sleep(0.1)
        # Return silent audio (WAV header + 1 second silence)
        silence = b"\x00" * 16000
        return TTSResult(
            audio_data=silence,
            format="wav",
            language=language,
            provider=self.name,
            processing_time=0.1,
        )

    async def health_check(self) -> dict:
        return {"name": self.name, "healthy": True, "latency_ms": 0}


# ──────────────────────────────────────────────────────────────────────
#  Main TTS Service
# ──────────────────────────────────────────────────────────────────────


class TTSService:
    """
    Main TTS service with provider abstraction and caching.
    """

    def __init__(self) -> None:
        self._settings = get_settings()
        self._providers: dict = {}
        self._cache: dict = {}  # text:lang → TTSResult
        self._initialised = False

    async def initialise(self) -> None:
        if self._initialised:
            return
        self._providers["sarvam"] = SarvamTTSProvider()
        self._providers["mock"] = MockTTSProvider()
        self._initialised = True
        logger.info("TTSService initialised")

    async def shutdown(self) -> None:
        for provider in self._providers.values():
            await provider.close()
        logger.info("TTSService shut down")

    async def synthesize(
        self,
        text: str,
        language: str = "en",
        voice: str = "default",
        speed: float = 1.0,
        provider: Optional[str] = None,
    ) -> TTSResult:
        """
        Synthesize speech from text.

        Args:
            text: Text to synthesize
            language: Language code (e.g. "en", "ta")
            voice: Voice identifier
            speed: Speech speed (0.5-2.0)
            provider: Provider override

        Returns:
            TTSResult with audio data
        """
        if not text or not text.strip():
            raise ValueError("Text cannot be empty")

        # Check cache
        cache_key = f"{text}:{language}:{voice}:{speed}"
        if cache_key in self._cache:
            cached = self._cache[cache_key]
            cached.cached = True
            return cached

        # Get provider
        prov_name = provider or "sarvam"
        provider_instance = self._providers.get(prov_name, self._providers.get("mock"))

        try:
            result = await provider_instance.synthesize(text, language, voice, speed)
            self._cache[cache_key] = result
            return result
        except Exception as exc:
            logger.warning("TTS provider '%s' failed: %s", prov_name, exc)
            # Fallback to mock
            mock = self._providers.get("mock")
            if mock:
                return await mock.synthesize(text, language, voice, speed)
            raise

    def clear_cache(self) -> int:
        size = len(self._cache)
        self._cache.clear()
        return size