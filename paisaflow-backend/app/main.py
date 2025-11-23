"""
FastAPI application entry point.
Configures routes, middleware, and application lifecycle.
"""
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from contextlib import asynccontextmanager
from loguru import logger
import sys

from .config import get_settings
from .database import engine, Base
# Optional imports (may not be available in all environments)
try:
    from .routers import ocr
    _has_ocr_support = True
except ImportError:
    _has_ocr_support = False
    ocr = None

from .routers import (
    auth,
    users,
    transactions,
    sms_parser,
    predictions,
    recommendations,
    reserves,
    budget_tiers
)

settings = get_settings()

# Configure logging
logger.remove()
logger.add(
    sys.stdout,
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>",
    level="INFO" if not settings.DEBUG else "DEBUG"
)
logger.add(
    "logs/paisaflow_{time}.log",
    rotation="1 day",
    retention="30 days",
    level="INFO"
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    Handles startup and shutdown events.
    """
    # Startup
    logger.info("🚀 Starting PaisaFlow API")
    logger.info(f"Environment: {'DEBUG' if settings.DEBUG else 'PRODUCTION'}")
    logger.info(f"Database: {settings.DATABASE_URL.split('@')[-1]}")
    logger.info(f"Database: {settings.MONGO_URI.split('//')[-1]}")
    
    # Create database tables (in production, use Alembic migrations)
    # async with engine.begin() as conn:
    #     await conn.run_sync(Base.metadata.create_all)
    
    yield
    
    # Shutdown
    logger.info("👋 Shutting down PaisaFlow API")
    if hasattr(engine, 'dispose'):
        engine.dispose()


# Initialize FastAPI application
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="""
<h1>PaisaFlow - AI Financial Coach API</h1>
<p><strong>Intelligent financial coaching for gig workers and irregular income earners.</strong></p>

<h2>Features</h2>
<ul>
  <li><strong>LSTM-based Income Forecasting</strong> – Predict P10/P50/P90 income ranges</li>
  <li><strong>Smart Budget Tiers</strong> – Survival, Comfortable, and Surplus budgets</li>
  <li><strong>Four-Layer Reserve System</strong> – Structured emergency fund strategy</li>
  <li><strong>OCR Bank Statements</strong> – Extract transactions from PDFs/images</li>
  <li><strong>SMS Parsing</strong> – Automatic transaction detection from SMS</li>
  <li><strong>Proactive Agents</strong> – Shortfall warnings, surplus alerts, pattern insights</li>
  <li><strong>Real-time Notifications</strong> – Stay informed about your finances</li>
</ul>

<h2>Authentication</h2>
<p>Most endpoints require JWT authentication. Use <code>/auth/login</code> to obtain a token.</p>
    """,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/api/openapi.json",
    lifespan=lifespan
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Exception Handlers
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle validation errors with detailed messages"""
    logger.warning(f"Validation error: {exc.errors()}")
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "detail": exc.errors(),
            "message": "Request validation failed"
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle unexpected errors"""
    logger.error(f"Unhandled exception: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "message": "Internal server error",
            "detail": str(exc) if settings.DEBUG else "An unexpected error occurred"
        }
    )


# Health check endpoint
@app.get("/health", tags=["Health"])
async def health_check():
    """
    Health check endpoint for monitoring.
    Returns application status and version.
    """
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": "debug" if settings.DEBUG else "production"
    }


# Root endpoint
@app.get("/", tags=["Root"])
async def root():
    """
    Root endpoint with API information.
    """
    return {
        "message": "Welcome to PaisaFlow API",
        "description": "AI-powered financial coach for irregular income earners",
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "redoc": "/redoc"
    }


# Include routers with versioning
API_V1_PREFIX = "/api/v1"

app.include_router(auth.router, prefix=API_V1_PREFIX, tags=["Authentication"])
app.include_router(users.router, prefix=API_V1_PREFIX, tags=["Users"])
app.include_router(transactions.router, prefix=API_V1_PREFIX, tags=["Transactions"])

# Optional OCR router
if _has_ocr_support and ocr is not None:
    app.include_router(ocr.router, prefix=API_V1_PREFIX, tags=["OCR"])
    
app.include_router(sms_parser.router, prefix=API_V1_PREFIX, tags=["SMS Parser"])
app.include_router(predictions.router, prefix=API_V1_PREFIX, tags=["Predictions"])
app.include_router(recommendations.router, prefix=API_V1_PREFIX, tags=["Recommendations"])
app.include_router(reserves.router, prefix=API_V1_PREFIX, tags=["Reserves"])
app.include_router(budget_tiers.router, prefix=API_V1_PREFIX, tags=["Budget Tiers"])



# Middleware for request logging
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all incoming requests"""
    logger.debug(f"📥 {request.method} {request.url.path}")
    response = await call_next(request)
    logger.debug(f"📤 {request.method} {request.url.path} - {response.status_code}")
    return response


if __name__ == "__main__":
    import uvicorn
    import os
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=port,
        reload=settings.DEBUG,
        log_level="info"
    )
