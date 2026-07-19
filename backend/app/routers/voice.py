from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from fastapi.responses import JSONResponse
from typing import Optional
import logging
import base64

from app.auth.dependencies import get_current_user
from app.models.user import User
from app.schemas.voice import VoiceProcessRequest, VoiceProcessResponse
from app.services.voice_pipeline import VoicePipeline, VoicePipelineResult
from app.services.asr_service import ASRService
from app.services.translation_service import TranslationService
from app.services.llm_service import LLMService
from app.services.tts_service import TTSService

router = APIRouter(prefix="/voice", tags=["voice"])
logger = logging.getLogger(__name__)


# ── Dependency: get voice pipeline services ──────────────────────────

async def get_voice_pipeline(request) -> VoicePipeline:
    """Get VoicePipeline instance from app state."""
    pipeline: Optional[VoicePipeline] = getattr(request.app.state, "voice_pipeline", None)
    if pipeline is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Voice pipeline not available",
        )
    return pipeline


@router.post("/upload", response_model=VoiceProcessResponse)
async def upload_voice(
    file: UploadFile = File(..., description="Audio file"),
    language: str = Form("en", description="Target language"),
    current_user: User = Depends(get_current_user),
    pipeline: VoicePipeline = Depends(get_voice_pipeline),
):
    """
    Upload voice file for complete processing.
    
    Pipeline: Audio → ASR → Translation → LLM → TTS → Audio response
    
    Supported formats: wav, mp3, m4a, ogg, webm, flac
    Max file size: 10MB
    Max duration: 60 seconds
    
    Returns:
        - transcript: Transcribed text
        - translated_text: Translated text (if applicable)
        - response_text: LLM-generated response
        - response_audio_base64: Synthesized audio response
        - processing_steps: Pipeline execution details
    """
    # Validate file type
    if not file.content_type or not file.content_type.startswith("audio/"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File must be an audio file"
        )
    
    # Read file content
    audio_data = await file.read()
    
    # Process through voice pipeline
    try:
        result = await pipeline.process(
            audio_data=audio_data,
            content_type=file.content_type,
            user_language=language,
            user_id=str(current_user.id),
        )
    except Exception as e:
        logger.error(f"Voice pipeline failed: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Voice processing failed: {str(e)}"
        )
    
    if result.error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=result.error,
        )
    
    # Encode audio as base64
    audio_base64 = base64.b64encode(result.response_audio).decode("utf-8")
    
    return VoiceProcessResponse(
        transcript=result.transcript,
        translated_text=result.translated_text,
        response_text=result.response_text,
        response_audio_base64=audio_base64,
        audio_format=result.audio_format,
        source_language=result.source_language,
        target_language=result.target_language,
        processing_steps=result.processing_steps,
        total_processing_time=result.total_processing_time,
        cached=result.cached,
    )


@router.post("/process", response_model=VoiceProcessResponse)
async def process_voice(
    request: VoiceProcessRequest,
    current_user: User = Depends(get_current_user),
    pipeline: VoicePipeline = Depends(get_voice_pipeline),
):
    """
    Process voice input from base64 data or URL.
    
    Request body:
    ```json
    {
        "language": "en",
        "user_id": "optional-user-id",
        "audio_base64": "base64-encoded-audio",
        "content_type": "audio/wav"
    }
    ```
    
    Or with URL:
    ```json
    {
        "language": "ta",
        "audio_url": "https://example.com/audio.wav"
    }
    ```
    """
    # Get audio data
    audio_data = None
    content_type = "audio/wav"
    
    if request.audio_base64:
        try:
            audio_data = base64.b64decode(request.audio_base64)
            content_type = request.content_type or "audio/wav"
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid base64 audio data: {str(e)}"
            )
    elif request.audio_url:
        # Download from URL
        import aiohttp
        async with aiohttp.ClientSession() as session:
            async with session.get(request.audio_url) as resp:
                if resp.status != 200:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Failed to download audio from URL: {resp.status}"
                    )
                audio_data = await resp.read()
                content_type = resp.content_type or "audio/wav"
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either audio_base64 or audio_url is required"
        )
    
    # Process through voice pipeline
    try:
        result = await pipeline.process(
            audio_data=audio_data,
            content_type=content_type,
            user_language=request.language,
            user_id=request.user_id,
        )
    except Exception as e:
        logger.error(f"Voice pipeline failed: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Voice processing failed: {str(e)}"
        )
    
    if result.error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=result.error,
        )
    
    # Encode audio as base64
    audio_base64 = base64.b64encode(result.response_audio).decode("utf-8")
    
    return VoiceProcessResponse(
        transcript=result.transcript,
        translated_text=result.translated_text,
        response_text=result.response_text,
        response_audio_base64=audio_base64,
        audio_format=result.audio_format,
        source_language=result.source_language,
        target_language=result.target_language,
        processing_steps=result.processing_steps,
        total_processing_time=result.total_processing_time,
        cached=result.cached,
    )


@router.get("/health")
async def voice_health(
    pipeline: VoicePipeline = Depends(get_voice_pipeline),
):
    """Get health status of all voice services."""
    try:
        # This would ideally query each service's health check
        return {
            "status": "healthy",
            "pipeline": "ready",
            "supported_formats": list(pipeline.SUPPORTED_FORMATS.keys()),
            "max_file_size_mb": pipeline.MAX_FILE_SIZE / (1024 * 1024),
            "max_duration_seconds": pipeline.MAX_DURATION,
        }
    except Exception as e:
        logger.error(f"Voice health check failed: {str(e)}")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "unhealthy", "error": str(e)},
        )
