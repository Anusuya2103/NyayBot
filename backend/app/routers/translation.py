"""Translation API endpoints for NyayBot."""

from __future__ import annotations

import time
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse

from app.schemas.translation import (
    TranslationRequest, TranslationResponse, BatchTranslationRequest,
    BatchTranslationResponse, BatchTranslationItem,
    LanguageDetectionRequest, LanguageDetectionResponse,
    TransliterationRequest, TransliterationResponse,
    TranslationStatusResponse, ProviderInfo,
)
from app.services.translation_service import TranslationService, TranslationResult

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/translate", tags=["translation"])


# ── Dependency: get the translation service ──────────────────────────

# We store the service on app.state in main.py lifespan.
# This function retrieves it and provides it to route handlers.
async def get_translation_service(request: Request) -> TranslationService:
    """Dependency to get the TranslationService instance from app state."""
    service: Optional[TranslationService] = getattr(request.app.state, "translation_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Translation service not available",
        )
    return service


# ── Helper: convert TranslationResult to TranslationResponse ─────────

def _result_to_response(result: TranslationResult) -> TranslationResponse:
    return TranslationResponse(
        original_text=result.original_text,
        translated_text=result.translated_text,
        source_language=result.source_language,
        target_language=result.target_language,
        provider=result.provider,
        processing_time=round(result.processing_time, 3),
        characters=result.characters,
        cached=result.cached,
    )


# ── Endpoints ────────────────────────────────────────────────────────


@router.post("", response_model=TranslationResponse)
async def translate_text(
    request: TranslationRequest,
    service: TranslationService = Depends(get_translation_service),
):
    """
    Translate text from one language to another.

    Request body:
    ```json
    {
        "text": "Hello, how are you?",
        "source_language": "en",
        "target_language": "ta"
    }
    ```

    If ``source_language`` is omitted, auto-detection is performed.

    Response:
    ```json
    {
        "original_text": "Hello, how are you?",
        "translated_text": "வணக்கம், நீங்கள் எப்படி இருக்கிறீர்கள்?",
        "source_language": "en",
        "target_language": "ta",
        "provider": "google",
        "processing_time": 0.452,
        "characters": 18,
        "cached": false
    }
    ```
    """
    try:
        result = await service.translate(
            text=request.text,
            target_language=request.target_language,
            source_language=request.source_language,
            provider=request.provider,
        )
    except Exception as exc:
        logger.exception("Translation failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Translation failed: {exc}",
        )

    if result.error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=result.error,
        )

    return _result_to_response(result)


@router.post("/batch", response_model=BatchTranslationResponse)
async def batch_translate(
    request: BatchTranslationRequest,
    service: TranslationService = Depends(get_translation_service),
):
    """
    Translate multiple texts in parallel.

    Request body:
    ```json
    {
        "texts": ["Hello", "Thank you", "Good morning"],
        "source_language": "en",
        "target_language": "ta"
    }
    ```
    """
    start = time.monotonic()
    try:
        results = await service.batch_translate(
            texts=request.texts,
            target_language=request.target_language,
            source_language=request.source_language,
        )
    except Exception as exc:
        logger.exception("Batch translation failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Batch translation failed: {exc}",
        )

    items = []
    total_chars = 0
    for idx, r in enumerate(results):
        items.append(BatchTranslationItem(
            index=idx,
            original_text=r.original_text,
            translated_text=r.translated_text,
            source_language=r.source_language,
            characters=r.characters,
        ))
        total_chars += r.characters

    total_time = time.monotonic() - start
    return BatchTranslationResponse(
        translations=items,
        target_language=request.target_language,
        provider=results[0].provider if results else "none",
        total_processing_time=round(total_time, 3),
        total_characters=total_chars,
    )


@router.post("/detect", response_model=LanguageDetectionResponse)
async def detect_language(
    request: LanguageDetectionRequest,
    service: TranslationService = Depends(get_translation_service),
):
    """
    Detect the language of a given text.

    Request body:
    ```json
    {
        "text": "வணக்கம்"
    }
    ```

    Response:
    ```json
    {
        "detected_language": "ta",
        "confidence": 0.98,
        "language_name": "Tamil"
    }
    ```
    """
    try:
        lang_code, confidence = await service.detect_language(request.text)
    except Exception as exc:
        logger.exception("Language detection failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Language detection failed: {exc}",
        )

    from app.services.translation_service import LANGUAGE_NAMES
    return LanguageDetectionResponse(
        detected_language=lang_code,
        confidence=round(confidence, 2),
        language_name=LANGUAGE_NAMES.get(lang_code, lang_code.upper()),
    )


@router.post("/transliterate", response_model=TransliterationResponse)
async def transliterate_text(
    request: TransliterationRequest,
    service: TranslationService = Depends(get_translation_service),
):
    """
    Transliterate text between scripts.

    Request body:
    ```json
    {
        "text": "Vanakkam",
        "source_script": "en",
        "target_script": "ta"
    }
    ```

    Response:
    ```json
    {
        "original_text": "Vanakkam",
        "transliterated_text": "வணக்கம்",
        "source_script": "en",
        "target_script": "ta",
        "provider": "sarvam",
        "processing_time": 0.3,
        "characters": 7
    }
    ```
    """
    start = time.monotonic()
    try:
        transliterated = await service.transliterate(
            text=request.text,
            target_script=request.target_script,
            source_script=request.source_script,
        )
    except Exception as exc:
        logger.exception("Transliteration failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Transliteration failed: {exc}",
        )

    processing_time = time.monotonic() - start
    return TransliterationResponse(
        original_text=request.text,
        transliterated_text=transliterated,
        source_script=request.source_script,
        target_script=request.target_script,
        provider="sarvam",
        processing_time=round(processing_time, 3),
        characters=len(request.text),
    )


@router.post("/cache/clear", status_code=status.HTTP_200_OK)
async def clear_translation_cache(
    service: TranslationService = Depends(get_translation_service),
):
    """Clear the in-memory translation cache."""
    cleared = service.clear_cache()
    return {"message": f"Cache cleared ({cleared} entries)", "cleared": cleared}


@router.get("/status", response_model=TranslationStatusResponse)
async def translation_status(
    service: TranslationService = Depends(get_translation_service),
):
    """
    Get detailed status of the translation system.

    Returns health of each provider, cache stats, and metrics.
    """
    try:
        status_data = await service.get_status()
    except Exception as exc:
        logger.exception("Failed to get translation status")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Status check failed: {exc}",
        )

    providers = []
    for p in status_data.get("providers", []):
        providers.append(ProviderInfo(
            name=p["name"],
            status=p.get("status", "unknown"),
            supported_languages=p.get("supported_languages", []),
            features=p.get("features", []),
            latency_ms=p.get("latency_ms"),
        ))

    metrics = status_data.get("metrics", {})
    return TranslationStatusResponse(
        active_provider=status_data.get("active_provider", "unknown"),
        fallback_provider=(
            status_data.get("fallback_providers", [["none"]])[0]
            if status_data.get("fallback_providers")
            else "none"
        ),
        providers=providers,
        cache_size=status_data.get("cache_size", 0),
        uptime_seconds=metrics.get("uptime_seconds", 0),
    )


@router.get("/languages")
async def list_languages(
    service: TranslationService = Depends(get_translation_service),
):
    """
    List all supported languages across all providers.
    """
    from app.services.translation_service import LANGUAGE_NAMES
    languages = service.supported_languages
    return {
        "languages": sorted(languages),
        "language_names": {lang: LANGUAGE_NAMES.get(lang, lang.upper()) for lang in sorted(languages)},
        "total": len(languages),
    }