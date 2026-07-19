"""Pydantic schemas for the translation API."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator
from typing import List, Optional


# ──────────────────────────────────────────────────────────────────────
#  Request schemas
# ──────────────────────────────────────────────────────────────────────


class TranslationRequest(BaseModel):
    """Single text translation request."""
    text: str = Field(..., min_length=1, max_length=10000, description="Text to translate")
    source_language: Optional[str] = Field(None, min_length=2, max_length=10, description="Source language code (auto-detect if omitted)")
    target_language: str = Field(..., min_length=2, max_length=10, description="Target language code")
    provider: Optional[str] = Field(None, description="Translation provider override")


class BatchTranslationRequest(BaseModel):
    """Batch text translation request."""
    texts: List[str] = Field(..., min_length=1, max_length=100, description="List of texts to translate")
    source_language: Optional[str] = Field(None, min_length=2, max_length=10)
    target_language: str = Field(..., min_length=2, max_length=10)


class LanguageDetectionRequest(BaseModel):
    """Language detection request."""
    text: str = Field(..., min_length=1, max_length=10000)
    hint_languages: Optional[List[str]] = Field(None, description="Hint list of possible languages")


class TransliterationRequest(BaseModel):
    """Transliteration request."""
    text: str = Field(..., min_length=1, max_length=10000)
    source_script: str = Field("en", min_length=2, max_length=10, description="Source script code (en=Latin)")
    target_script: str = Field(..., min_length=2, max_length=10, description="Target script code (ta=Tamil)")


# ──────────────────────────────────────────────────────────────────────
#  Response schemas
# ──────────────────────────────────────────────────────────────────────


class TranslationResponse(BaseModel):
    """Single translation response."""
    original_text: str = Field(..., description="Original input text")
    translated_text: str = Field(..., description="Translated output text")
    source_language: str = Field(..., description="Detected or provided source language code")
    target_language: str = Field(..., description="Target language code")
    provider: str = Field(..., description="Translation provider used")
    processing_time: float = Field(..., description="Processing time in seconds")
    characters: int = Field(..., description="Number of characters processed")
    cached: bool = Field(False, description="Whether the result was served from cache")


class BatchTranslationItem(BaseModel):
    """Single item in a batch response."""
    index: int
    original_text: str
    translated_text: str
    source_language: str
    characters: int


class BatchTranslationResponse(BaseModel):
    """Batch translation response."""
    translations: List[BatchTranslationItem]
    target_language: str
    provider: str
    total_processing_time: float
    total_characters: int


class LanguageDetectionResponse(BaseModel):
    """Language detection response."""
    detected_language: str
    confidence: float
    language_name: str


class TransliterationResponse(BaseModel):
    """Transliteration response."""
    original_text: str
    transliterated_text: str
    source_script: str
    target_script: str
    provider: str
    processing_time: float
    characters: int


class ProviderInfo(BaseModel):
    """Information about a translation provider."""
    name: str
    status: str = Field(..., description="healthy / unhealthy / not_configured")
    supported_languages: List[str]
    features: List[str] = []
    latency_ms: Optional[float] = None


class TranslationStatusResponse(BaseModel):
    """Health and status of the translation system."""
    active_provider: str
    fallback_provider: str
    providers: List[ProviderInfo]
    cache_size: int
    uptime_seconds: float