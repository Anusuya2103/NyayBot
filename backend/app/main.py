"""
NyayBot API — FastAPI Application Entry Point

Middleware order (outermost → innermost / first to execute → last to execute):
  1. RequestIDMiddleware   — injects X-Request-ID into every request/response
  2. CORSMiddleware        — handles CORS preflight (OPTIONS) before anything else
  3. RateLimitMiddleware   — enforces per-client rate limits (after CORS, before auth)
  4. Auth / Router handlers — business logic & authentication

Why this order:
  - CORS MUST be first: if a preflight OPTIONS request is rate-limited, the
    browser never sees the CORS headers and the real request is blocked.
  - Rate limiting MUST be before auth: otherwise an attacker can hammer the
    auth endpoints with valid tokens and exhaust database / LLM resources.
  - Rate limiting MUST be after CORS: so that legitimate cross-origin traffic
    is not penalised.
"""

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from contextlib import asynccontextmanager
import uvicorn
import logging

from app.config.config import get_settings
from app.config.logging import setup_logging, get_logger
from app.routers import auth, chat, authority, voice, documents, complaints, feedback, bookmarks, analytics, translation, search
from app.middleware.request_id import RequestIDMiddleware
from app.middleware.rate_limit import RateLimitMiddleware
from app.database.database import engine
from app.services.cache_service import CacheService
from app.core.exceptions import NyayBotException

# Setup logging first
settings = get_settings()
setup_logging(settings.LOG_LEVEL, settings.LOG_FORMAT)
logger = get_logger(__name__)


# ─────────────────────────────────────────────────────────────────────
#  Lifespan manager
# ─────────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan — manages startup / shutdown of services."""
    logger.info("Starting NyayBot API...")

    # ── Initialise cache (Redis) ─────────────────────────────────────
    cache_service = None
    try:
        cache_service = CacheService()
        await cache_service.connect()
        app.state.cache_service = cache_service
        logger.info("Cache service (Redis) initialised")
    except Exception as e:
        logger.warning("Cache service not available — rate limiter will use in-memory store: %s", str(e))
        app.state.cache_service = None

    # ── Initialise Translation Service ──────────────────────────────
    translation_service = None
    try:
        from app.services.translation_service import TranslationService
        translation_service = TranslationService()
        await translation_service.initialise()
        app.state.translation_service = translation_service
        logger.info(
            "Translation service initialised (provider=%s, langs=%d)",
            settings.TRANSLATION_PROVIDER,
            len(translation_service.supported_languages),
        )
    except Exception as e:
        logger.warning("Translation service not available: %s", str(e))
        app.state.translation_service = None

    # ── Initialise LLM Service ──────────────────────────────────────
    llm_service = None
    try:
        from app.services.llm_service import LLMService
        llm_service = LLMService()
        await llm_service.initialise()
        app.state.llm_service = llm_service
        logger.info(
            "LLM service initialised (provider=%s)",
            settings.LLM_TYPE,
        )
    except Exception as e:
        logger.warning("LLM service not available: %s", str(e))
        app.state.llm_service = None

    # ── Initialise Voice Pipeline ───────────────────────────────────
    voice_pipeline = None
    try:
        from app.services.voice_pipeline import VoicePipeline
        from app.services.asr_service import ASRService
        from app.services.tts_service import TTSService
        
        asr_service = ASRService()
        tts_service = TTSService()
        await tts_service.initialise()
        
        voice_pipeline = VoicePipeline(
            asr_service=asr_service,
            translation_service=translation_service,
            llm_service=llm_service,
            tts_service=tts_service,
        )
        app.state.voice_pipeline = voice_pipeline
        logger.info("Voice pipeline initialised")
    except Exception as e:
        logger.warning("Voice pipeline not available: %s", str(e))
        app.state.voice_pipeline = None

    # ── Initialise Semantic Search Services ─────────────────────────
    embedding_service = None
    vector_store = None
    search_service = None
    try:
        from app.services.embeddings_service import EmbeddingService
        from app.services.vector_store import FAISSVectorStore
        from app.services.search_service import HybridSearchService
        
        embedding_service = EmbeddingService()
        await embedding_service.initialize()
        
        vector_store = FAISSVectorStore()
        await vector_store.initialize()
        
        search_service = HybridSearchService(
            embedding_service=embedding_service,
            vector_store=vector_store,
        )
        
        # Inject into document service
        from app.services.document_service import DocumentService
        doc_service = DocumentService()
        doc_service.set_services(embedding_service, vector_store)
        
        app.state.embedding_service = embedding_service
        app.state.vector_store = vector_store
        app.state.search_service = search_service
        app.state.document_service = doc_service
        
        logger.info("Semantic search services initialised")
    except Exception as e:
        logger.warning("Semantic search services not available: %s", str(e))
        app.state.embedding_service = None
        app.state.vector_store = None
        app.state.search_service = None

    # ── Initialise Analytics Service ─────────────────────────────────
    analytics_service = None
    try:
        from app.services.analytics_service import AnalyticsService
        from app.middleware.analytics import AnalyticsMiddleware
        
        analytics_service = AnalyticsService()
        app.state.analytics_service = analytics_service
        
        # Add analytics middleware
        app.add_middleware(AnalyticsMiddleware, analytics_service=analytics_service)
        
        logger.info("Analytics service initialised")
    except Exception as e:
        logger.warning("Analytics service not available: %s", str(e))
        app.state.analytics_service = None

    # ── Start rate-limiter background tasks (in-memory GC) ──────────
    # The middleware instance is stored in a global variable during init
    # so we can call its lifecycle hooks.
    from app.middleware.rate_limit import _rate_limiter_instance
    rate_limiter = _rate_limiter_instance
    if rate_limiter is not None:
        await rate_limiter.start()
        logger.debug("Rate-limiter background tasks started")

    logger.info("NyayBot API started successfully")

    yield  # ── Application runs here ────────────────────────────────

    # ── Shutdown ────────────────────────────────────────────────────
    logger.info("Shutting down NyayBot API...")

    if rate_limiter is not None:
        await rate_limiter.stop()
        logger.debug("Rate-limiter background tasks stopped")

    await engine.dispose()
    if voice_pipeline is not None:
        # VoicePipeline doesn't have shutdown, but its components do
        pass

    if llm_service is not None:
        await llm_service.shutdown()

    if translation_service is not None:
        await translation_service.shutdown()

    if embedding_service is not None:
        # Embedding service cleanup if needed
        pass

    if cache_service is not None:
        await cache_service.disconnect()

    logger.info("NyayBot API shut down successfully")


# ─────────────────────────────────────────────────────────────────────
#  FastAPI application instance
# ─────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="NyayBot API",
    description="AI-powered legal assistant for India",
    version=settings.APP_VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)


# ─────────────────────────────────────────────────────────────────────
#  Middleware stack (order is critical — see docstring at top)
# ─────────────────────────────────────────────────────────────────────

# 1. Request ID — runs first so every downstream component has a trace ID
app.add_middleware(RequestIDMiddleware)

# 2. CORS — must be early so preflight OPTIONS are answered before rate checks
cors_origins = settings.CORS_ORIGINS if isinstance(settings.CORS_ORIGINS, list) else [settings.CORS_ORIGINS]

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:5174", "http://localhost:3000", "http://127.0.0.1:5173", "http://127.0.0.1:5174"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)

# 3. Rate Limiting — protects all endpoints (except excluded paths) from abuse.
#    The cache_service is resolved lazily from app.state so it works even if
#    Redis was unavailable at startup.
app.add_middleware(RateLimitMiddleware)

# 4. Analytics — tracks all API requests (added in lifespan after services init)


# ─────────────────────────────────────────────────────────────────────
#  Routers
# ─────────────────────────────────────────────────────────────────────
app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(chat.router, prefix=settings.API_V1_PREFIX)
app.include_router(authority.router, prefix=settings.API_V1_PREFIX)
app.include_router(voice.router, prefix=settings.API_V1_PREFIX)
app.include_router(documents.router, prefix=settings.API_V1_PREFIX)
app.include_router(complaints.router, prefix=settings.API_V1_PREFIX)
app.include_router(feedback.router, prefix=settings.API_V1_PREFIX)
app.include_router(bookmarks.router, prefix=settings.API_V1_PREFIX)
app.include_router(analytics.router, prefix=settings.API_V1_PREFIX)
app.include_router(translation.router, prefix=settings.API_V1_PREFIX)
app.include_router(search.router, prefix=settings.API_V1_PREFIX)


# ─────────────────────────────────────────────────────────────────────
#  Exception handlers
# ─────────────────────────────────────────────────────────────────────

@app.exception_handler(NyayBotException)
async def nyaybot_exception_handler(request: Request, exc: NyayBotException):
    """Handle custom NyayBot exceptions"""
    logger.error(
        f"NyayBot exception: {exc.error_code} - {exc.message}",
        extra={"details": exc.details},
    )
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.error_code,
            "message": exc.message,
            "details": exc.details,
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle validation errors"""
    errors = []
    for error in exc.errors():
        field = ".".join(str(loc) for loc in error["loc"])
        errors.append({"field": field, "message": error["msg"]})

    logger.warning("Validation error: %s", errors)
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": "VALIDATION_ERROR",
            "message": "Invalid request data",
            "details": {"errors": errors},
        },
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Handle unhandled exceptions"""
    logger.error("Unhandled exception: %s", str(exc), exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected error occurred",
        },
    )


# ─────────────────────────────────────────────────────────────────────
#  Health endpoints (excluded from rate limiting)
# ─────────────────────────────────────────────────────────────────────

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
    }


@app.get("/health/readiness")
async def readiness_check():
    """Readiness probe for Kubernetes"""
    try:
        from app.database.database import async_session_factory
        async with async_session_factory() as session:
            await session.execute("SELECT 1")
    except Exception as e:
        logger.error("Readiness check failed: %s", str(e))
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "unhealthy", "reason": "Database connection failed"},
        )

    return {"status": "ready"}


@app.get("/health/liveness")
async def liveness_check():
    """Liveness probe for Kubernetes"""
    return {"status": "alive"}


# ─────────────────────────────────────────────────────────────────────
#  Direct execution
# ─────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.APP_DEBUG,
        workers=4 if not settings.APP_DEBUG else 1,
    )