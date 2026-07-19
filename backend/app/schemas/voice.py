"""Pydantic schemas for the voice API."""

from __future__ import annotations

from pydantic import BaseModel, Field
from typing import Optional


class VoiceProcessRequest(BaseModel):
    """Request to process voice input."""
    language: str = Field("en", description="User's preferred language (en, ta, hi, etc.)")
    user_id: Optional[str] = Field(None, description="User identifier")


class VoiceProcessResponse(BaseModel):
    """Response from voice processing."""
    transcript: str = Field(..., description="Transcribed text from audio")
    translated_text: Optional[str] = Field(None, description="Translated text (if different from transcript)")
    response_text: str = Field(..., description="LLM-generated response")
    response_audio_base64: str = Field(..., description="Synthesized audio as base64")
    audio_format: str = Field(..., description="Audio format (mp3, wav, etc.)")
    source_language: str = Field(..., description="Detected source language")
    target_language: str = Field(..., description="Target language")
    processing_steps: list = Field(..., description="Pipeline execution steps")
    total_processing_time: float = Field(..., description="Total time in seconds")
    cached: bool = Field(False, description="Whether result was cached")
    error: Optional[str] = Field(None, description="Error message if any")


class VoiceHealthResponse(BaseModel):
    """Health status of voice services."""
    asr: dict
    translation: dict
    llm: dict
    tts: dict