"""FastAPI main application module."""

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.exceptions import (
    AuthenticationException,
    ForbiddenException,
    NotFoundException,
    ValidationException,
)
from app.modules.social.comments_router import router as comments_router
from app.modules.social.feed_router import router as feed_router
from app.modules.social.likes_router import router as likes_router
from app.modules.social.posts_router import router as posts_router
from app.modules.users.auth_router import router as auth_router
from app.modules.users.users_router import router as users_router

app = FastAPI(
    title="Mini Social Network API",
    description="Asynchronous backend API for a mini social network built with FastAPI, PostgreSQL, and Celery.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==========================================
# Domain Exceptions Handlers
# ==========================================

@app.exception_handler(AuthenticationException)
async def authentication_exception_handler(request: Request, exc: AuthenticationException):
    return JSONResponse(
        status_code=status.HTTP_401_UNAUTHORIZED,
        content={"detail": exc.message},
        headers={"WWW-Authenticate": "Bearer"},
    )


@app.exception_handler(ForbiddenException)
async def forbidden_exception_handler(request: Request, exc: ForbiddenException):
    return JSONResponse(
        status_code=status.HTTP_403_FORBIDDEN,
        content={"detail": exc.message},
    )


@app.exception_handler(NotFoundException)
async def not_found_exception_handler(request: Request, exc: NotFoundException):
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"detail": exc.message},
    )


@app.exception_handler(ValidationException)
async def validation_exception_handler(request: Request, exc: ValidationException):
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"detail": exc.message},
    )


# ==========================================
# Include Domain Routers
# ==========================================

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(posts_router)
app.include_router(comments_router)
app.include_router(likes_router)
app.include_router(feed_router)


@app.get("/health", tags=["Health"], summary="Health check endpoint")
async def health_check():
    """
    Simple status check endpoint.
    """
    return {"status": "healthy"}
