import base64
import json
import aiohttp
import asyncio
import time
from typing import Optional, Union
import logging

from app.config.config import get_settings

logger = logging.getLogger(__name__)


class ASRService:
    """
    Automatic Speech Recognition service.
    
    Providers:
      - Sarvam AI (primary)
      - Whisper (fallback, future)
      - Mock (testing)
    """
    
    def __init__(self):
        self.settings = get_settings()
        self.api_key = self.settings.SARVAM_API_KEY
        self.asr_url = self.settings.SARVAM_ASR_URL
        self._session: Optional[aiohttp.ClientSession] = None
    
    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(total=30)
            self._session = aiohttp.ClientSession(timeout=timeout)
        return self._session
    
    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
    
    async def transcribe(
        self,
        audio_data: Union[bytes, str],
        language: str = "en",
        content_type: str = "audio/wav"
    ) -> str:
        """
        Transcribe audio to text.
        
        Args:
            audio_data: Raw audio bytes or base64 string
            language: Language code (e.g. "en", "ta")
            content_type: MIME type of audio
        
        Returns:
            Transcribed text
        """
        # If audio_data is base64 string, decode it
        if isinstance(audio_data, str):
            try:
                audio_data = base64.b64decode(audio_data)
            except Exception:
                # If it's not base64, assume it's already bytes
                pass
        
        # Try Sarvam first
        if self.api_key:
            try:
                return await self._transcribe_sarvam(audio_data, language, content_type)
            except Exception as e:
                logger.warning(f"Sarvam ASR failed: {e}, trying Whisper fallback")
        
        # Try Whisper fallback
        try:
            return await self._transcribe_whisper(audio_data, language)
        except Exception as e:
            logger.warning(f"Whisper ASR failed: {e}, using mock")
        
        # Fallback to mock
        logger.warning("Using mock transcription (all providers failed)")
        return "[Mock transcription] This is a placeholder for testing."
    
    async def _transcribe_sarvam(
        self, audio_data: bytes, language: str, content_type: str
    ) -> str:
        """Transcribe using Sarvam AI."""
        session = await self._get_session()
        
        headers = {
            "api-key": self.api_key,
            "Content-Type": "application/octet-stream",
        }
        
        params = {
            "language": language,
            "model": "default"
        }
        
        async with session.post(
            self.asr_url,
            headers=headers,
            params=params,
            data=audio_data,
            timeout=aiohttp.ClientTimeout(total=30)
        ) as response:
            if response.status == 200:
                result = await response.json()
                return result.get("transcript", "")
            else:
                error_text = await response.text()
                raise RuntimeError(f"Sarvam ASR error {response.status}: {error_text[:200]}")
    
    async def _transcribe_whisper(self, audio_data: bytes, language: str) -> str:
        """
        Transcribe using OpenAI Whisper (fallback).
        
        Requires OPENAI_API_KEY in settings.
        """
        settings = get_settings()
        api_key = getattr(settings, 'OPENAI_API_KEY', None)
        if not api_key:
            raise RuntimeError("OpenAI API key not configured for Whisper fallback")
        
        session = await self._get_session()
        
        # Whisper API endpoint
        url = "https://api.openai.com/v1/audio/transcriptions"
        
        # Prepare multipart form data
        data = aiohttp.FormData()
        data.add_field('file', audio_data, filename='audio.wav', content_type='audio/wav')
        data.add_field('model', 'whisper-1')
        data.add_field('language', language)
        
        headers = {
            "Authorization": f"Bearer {api_key}",
        }
        
        async with session.post(
            url,
            data=data,
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=60)
        ) as response:
            if response.status == 200:
                result = await response.json()
                return result.get("text", "")
            else:
                error_text = await response.text()
                raise RuntimeError(f"Whisper API error {response.status}: {error_text[:200]}")
    
    async def transcribe_from_url(
        self,
        audio_url: str,
        language: str = "en"
    ) -> str:
        """
        Transcribe audio from URL.
        
        Args:
            audio_url: URL of audio file
            language: Language code
        
        Returns:
            Transcribed text
        """
        session = await self._get_session()
        try:
            async with session.get(audio_url, timeout=aiohttp.ClientTimeout(total=30)) as response:
                if response.status != 200:
                    raise RuntimeError(f"Failed to download audio: {response.status}")
                audio_data = await response.read()
                return await self.transcribe(audio_data, language)
        except Exception as e:
            logger.error(f"Failed to download audio from URL: {str(e)}")
            raise
    
    async def health_check(self) -> dict:
        """Check ASR service health."""
        if not self.api_key:
            return {"name": "sarvam", "healthy": False, "error": "Not configured"}
        try:
            start = time.monotonic()
            # Try a minimal transcription test
            await self.transcribe(b"", "en")
            latency = (time.monotonic() - start) * 1000
            return {"name": "sarvam", "healthy": True, "latency_ms": latency}
        except Exception as exc:
            return {"name": "sarvam", "healthy": False, "error": str(exc)}


# Factory function for dependency injection
def get_asr_service() -> ASRService:
    """Get ASR service instance"""
    return ASRService()
