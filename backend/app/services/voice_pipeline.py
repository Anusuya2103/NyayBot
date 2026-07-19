"""
Complete Voice Pipeline for NyayBot.

Architecture:
  ┌─────────────────────────────────────────────────────────────────┐
  │                    VoicePipeline (Orchestrator)                 │
  ├─────────────────────────────────────────────────────────────────┤
  │  1. Audio Validation  →  format, size, duration checks          │
  │  2. Noise Filtering   →  optional preprocessing                  │
  │  3. ASR (Speech-to-Text)  →  Sarvam / Whisper fallback          │
  │  4. Language Detection   →  Unicode + API-based                  │
  │  5. Translation          →  TranslationService                   │
  │  6. LLM Processing       →  LLMService → LLMFactory             │
  │  7. Response Translation →  back to source language if needed    │
  │  8. TTS (Text-to-Speech) →  Sarvam / OpenAI / Google fallback   │
  │  9. Voice Caching        →  cache TTS results by text+lang       │
  └─────────────────────────────────────────────────────────────────┘

Supported audio formats: wav, mp3, m4a, ogg, webm, flac
Max file size: 10MB
Max duration: 60 seconds
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Tuple, Union

import aiohttp

from app.config.config import get_settings
from app.services.asr_service import ASRService
from app.services.translation_service import TranslationService
from app.services.llm_service import LLMService
from app.services.tts_service import TTSService

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────
#  Data classes
# ──────────────────────────────────────────────────────────────────────


@dataclass
class VoicePipelineResult:
    """Complete result from the voice pipeline."""
    transcript: str
    translated_text: Optional[str]
    response_text: str
    response_audio: bytes
    audio_format: str
    source_language: str
    target_language: str
    processing_steps: list
    total_processing_time: float
    cached: bool = False
    error: Optional[str] = None


@dataclass
class AudioValidationResult:
    """Result of audio validation."""
    valid: bool
    format: str
    duration_seconds: float
    size_bytes: int
    error: Optional[str] = None


# ──────────────────────────────────────────────────────────────────────
#  Voice Pipeline
# ──────────────────────────────────────────────────────────────────────


class VoicePipeline:
    """
    Complete voice processing pipeline.
    
    Orchestrates ASR → Translation → LLM → TTS with caching and fallbacks.
    """

    # Supported audio formats
    SUPPORTED_FORMATS = {
        "wav": ["audio/wav", "audio/wave", "audio/x-wav"],
        "mp3": ["audio/mpeg", "audio/mp3"],
        "m4a": ["audio/mp4", "audio/x-m4a"],
        "ogg": ["audio/ogg", "audio/vorbis"],
        "webm": ["audio/webm"],
        "flac": ["audio/flac"],
    }

    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
    MAX_DURATION = 60  # seconds

    def __init__(
        self,
        asr_service: ASRService,
        translation_service: TranslationService,
        llm_service: LLMService,
        tts_service: TTSService,
    ) -> None:
        self.asr_service = asr_service
        self.translation_service = translation_service
        self.llm_service = llm_service
        self.tts_service = tts_service
        self._settings = get_settings()

        # Cache for TTS results (text:lang → audio bytes)
        self._tts_cache: dict[str, tuple[bytes, float]] = {}
        self._cache_ttl = 86400  # 24 hours

    async def process(
        self,
        audio_data: bytes,
        content_type: str,
        user_language: str = "en",
        user_id: Optional[str] = None,
    ) -> VoicePipelineResult:
        """
        Process audio through the complete pipeline.
        
        Args:
            audio_data: Raw audio bytes
            content_type: MIME type of audio
            user_language: User's preferred language
            user_id: User identifier for logging
        
        Returns:
            VoicePipelineResult with transcript, response, and audio
        """
        start_time = time.monotonic()
        steps = []
        result = None

        try:
            # Step 1: Validate audio
            validation = await self._validate_audio(audio_data, content_type)
            if not validation.valid:
                raise ValueError(validation.error)
            steps.append({"step": "validation", "format": validation.format, "duration": validation.duration_seconds})
            logger.info(f"Audio validated: {validation.format}, {validation.duration_seconds}s, {validation.size_bytes} bytes")

            # Step 2: Transcribe (ASR)
            transcript, detected_lang = await self._transcribe(audio_data, content_type)
            steps.append({"step": "asr", "transcript": transcript[:100], "detected_language": detected_lang})
            logger.info(f"Transcribed: {transcript[:100]}... (lang: {detected_lang})")

            # Step 3: Translate to English if needed
            processing_lang = "en"
            translated_text = transcript
            if detected_lang == "ta" and user_language == "en":
                translation = await self.translation_service.translate(
                    transcript, target_language="en", source_language="ta"
                )
                translated_text = translation.translated_text
                steps.append({"step": "translation", "from": "ta", "to": "en", "text": translated_text[:100]})
                logger.info(f"Translated: {translated_text[:100]}...")
            elif detected_lang != "en":
                processing_lang = detected_lang

            # Step 4: Process with LLM
            llm_response = await self.llm_service.generate_response(
                prompt=translated_text,
                system_prompt=self._build_system_prompt(processing_lang),
                temperature=0.3,
                max_tokens=1024,
            )
            steps.append({"step": "llm", "response": llm_response[:100]})
            logger.info(f"LLM response: {llm_response[:100]}...")

            # Step 5: Translate response back if needed
            final_response = llm_response
            if detected_lang == "ta" and user_language == "en":
                back_translation = await self.translation_service.translate(
                    llm_response, target_language="ta", source_language="en"
                )
                final_response = back_translation.translated_text
                steps.append({"step": "back_translation", "from": "en", "to": "ta"})

            # Step 6: Synthesize speech (TTS)
            tts_result = await self._synthesize_speech(final_response, user_language)
            steps.append({"step": "tts", "format": tts_result.format, "cached": tts_result.cached})
            logger.info(f"TTS generated: {tts_result.format}, {len(tts_result.audio_data)} bytes")

            total_time = time.monotonic() - start_time

            result = VoicePipelineResult(
                transcript=transcript,
                translated_text=translated_text if detected_lang != user_language else None,
                response_text=final_response,
                response_audio=tts_result.audio_data,
                audio_format=tts_result.format,
                source_language=detected_lang,
                target_language=user_language,
                processing_steps=steps,
                total_processing_time=round(total_time, 3),
                cached=tts_result.cached,
            )

        except Exception as exc:
            logger.error(f"Voice pipeline error: {exc}", exc_info=True)
            total_time = time.monotonic() - start_time
            result = VoicePipelineResult(
                transcript="",
                translated_text=None,
                response_text=f"Error: {str(exc)}",
                response_audio=b"",
                audio_format="wav",
                source_language=user_language,
                target_language=user_language,
                processing_steps=steps,
                total_processing_time=round(total_time, 3),
                error=str(exc),
            )

        return result

    async def _validate_audio(
        self, audio_data: bytes, content_type: str
    ) -> AudioValidationResult:
        """Validate audio file format, size, and duration."""
        # Check size
        if len(audio_data) > self.MAX_FILE_SIZE:
            return AudioValidationResult(
                valid=False,
                format="",
                duration_seconds=0,
                size_bytes=len(audio_data),
                error=f"Audio file too large: {len(audio_data)} bytes (max {self.MAX_FILE_SIZE})",
            )

        # Detect format from content type
        format_detected = None
        for fmt, mime_types in self.SUPPORTED_FORMATS.items():
            if content_type in mime_types:
                format_detected = fmt
                break

        if not format_detected:
            # Try to detect from magic bytes
            format_detected = self._detect_format_from_bytes(audio_data)

        if not format_detected:
            return AudioValidationResult(
                valid=False,
                format="",
                duration_seconds=0,
                size_bytes=len(audio_data),
                error=f"Unsupported audio format: {content_type}",
            )

        # Estimate duration (rough: 16kHz mono 16-bit = 32KB/s)
        estimated_duration = len(audio_data) / 32000

        if estimated_duration > self.MAX_DURATION:
            return AudioValidationResult(
                valid=False,
                format=format_detected,
                duration_seconds=estimated_duration,
                size_bytes=len(audio_data),
                error=f"Audio too long: {estimated_duration:.1f}s (max {self.MAX_DURATION}s)",
            )

        return AudioValidationResult(
            valid=True,
            format=format_detected,
            duration_seconds=estimated_duration,
            size_bytes=len(audio_data),
        )

    def _detect_format_from_bytes(self, data: bytes) -> Optional[str]:
        """Detect audio format from magic bytes."""
        if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
            return "wav"
        elif data[:3] == b"ID3" or (data[0] == 0xFF and (data[1] & 0xE0) == 0xE0):
            return "mp3"
        elif data[:4] == b"OggS":
            return "ogg"
        elif data[:4] == b"fLaC":
            return "flac"
        elif data[:4] == b"\x00\x00\x00\x20ftypM4A":
            return "m4a"
        return None

    async def _transcribe(
        self, audio_data: bytes, content_type: str
    ) -> Tuple[str, str]:
        """
        Transcribe audio to text.
        
        Returns (transcript, detected_language).
        """
        try:
            transcript = await self.asr_service.transcribe(
                audio_data=audio_data,
                language="en",  # Auto-detect in ASR service
                content_type=content_type,
            )
            # Detect language from transcript
            detected_lang, _ = await self.translation_service.detect_language(transcript)
            return transcript, detected_lang
        except Exception as exc:
            logger.error(f"ASR failed: {exc}")
            raise RuntimeError(f"Speech recognition failed: {exc}")

    async def _synthesize_speech(self, text: str, language: str) -> "TTSResult":
        """
        Synthesize speech from text with caching.
        """
        # Check cache
        cache_key = hashlib.md5(f"{text}:{language}".encode()).hexdigest()
        if cache_key in self._tts_cache:
            cached_data, cached_time = self._tts_cache[cache_key]
            if time.monotonic() - cached_time < self._cache_ttl:
                from app.services.tts_service import TTSResult
                return TTSResult(
                    audio_data=cached_data,
                    format="mp3",
                    language=language,
                    provider="cache",
                    processing_time=0,
                    cached=True,
                )

        # Synthesize
        result = await self.tts_service.synthesize(text, language=language)

        # Cache result
        self._tts_cache[cache_key] = (result.audio_data, time.monotonic())

        return result

    def _build_system_prompt(self, language: str) -> str:
        """Build system prompt for LLM based on language."""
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

    def clear_cache(self) -> int:
        """Clear TTS cache."""
        size = len(self._tts_cache)
        self._tts_cache.clear()
        return size