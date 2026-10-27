"""FastAPI application factory."""

import asyncio
import logging
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from backend.api.v1.endpoints.ai_weekly_summary import router as ai_summary_router
from backend.api.v1.endpoints.auth import router as auth_router
from backend.api.v1.endpoints.native_open import router as native_open_router
from backend.api.v1.endpoints.digital_project_outcomes import router as digital_project_outcomes_router
from backend.api.v1.endpoints.digital_projects import progress_router as project_progress_types_router
from backend.api.v1.endpoints.digital_projects import router as digital_projects_router
from backend.api.v1.endpoints.digital_projects import type_router as project_types_router
from backend.api.v1.endpoints.digital_projects import unit_router as construction_units_router
from backend.api.v1.endpoints.organizations import router as organizations_router
from backend.api.v1.endpoints.pdf_tools import router as pdf_router
from backend.api.v1.endpoints.permissions import router as permissions_router
from backend.api.v1.endpoints.personal_plan import router as personal_plan_router
from backend.api.v1.endpoints.memos import router as memos_router
from backend.api.v1.endpoints.python_learning import router as python_learning_router
from backend.api.v1.endpoints.python_focus import router as python_focus_router
from backend.api.v1.endpoints.quick_links import router as quick_links_router
from backend.api.v1.endpoints.roles import router as roles_router
from backend.api.v1.endpoints.todos import router as todos_router
from backend.api.v1.endpoints.todos import weekly_router
from backend.api.v1.endpoints.users import router as users_router
from backend.api.v1.endpoints.work_types import router as work_types_router
from backend.core.config import settings
from backend.api.v1.endpoints.expense_menus import router as expense_menus_router
from backend.core.menu_migrations import ensure_menu_schema
from backend.core.reception_migrations import ensure_reception_schema
from backend.api.v1.endpoints.receptions import router as receptions_router
from backend.api.v1.endpoints.reception_wines import router as reception_wines_router
from backend.api.v1.endpoints.wildlife import router as wildlife_router
from backend.core.logging import configure_logging
from backend.core.migrations import ensure_task_management_schema
from backend.core.question_migrations import ensure_question_schema
from backend.core.research_plan_migrations import ensure_research_plan_schema
from backend.api.v1.endpoints.research_plans import router as research_plans_router
from backend.api.v1.endpoints.question_banks import router as question_banks_router

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"
FRONTEND_INDEX = FRONTEND_DIST / "index.html"
FRONTEND_ASSETS = FRONTEND_DIST / "assets"
LEGACY_INDEX = PROJECT_ROOT / "index.html"


def _frontend_index_path() -> Path:
    """Return the built frontend index, falling back to the legacy root index."""
    if FRONTEND_INDEX.exists():
        return FRONTEND_INDEX
    return LEGACY_INDEX


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    configure_logging()
    settings.validate_security_configuration()

    app = FastAPI(
        title="Todo App API",
        description="Todo management API with task tracking, weekly reports, tools, and learning modules.",
        version="2.0.0",
        docs_url="/api/docs" if (settings.debug or settings.enable_api_docs) else None,
        redoc_url="/api/redoc" if (settings.debug or settings.enable_api_docs) else None,
    )

    @app.on_event("startup")
    async def run_startup_migrations() -> None:
        """Run lightweight idempotent startup migrations."""
        if settings.app_env == "production" and settings.uses_default_secret:
            raise RuntimeError("SECRET_KEY must be changed to a strong random value before production startup")
        if not settings.debug and ("*" in settings.cors_origins or "*" in settings.trusted_hosts):
            raise RuntimeError("Production CORS and trusted hosts must use explicit allowlists")
        if not settings.debug and not settings.auth_cookie_secure:
            raise RuntimeError("AUTH_COOKIE_SECURE must be enabled in production")
        await ensure_menu_schema()
        await ensure_reception_schema()
        await ensure_question_schema()
        await ensure_research_plan_schema()
        try:
            await asyncio.wait_for(ensure_task_management_schema(), timeout=8)
        except Exception as exc:  # pragma: no cover - startup environment issues are logged only
            logger.warning("Startup migration did not complete; application will continue: %s", exc)

    @app.on_event("startup")
    async def start_reception_ai_worker() -> None:
        from backend.services.reception_ai_worker import run_worker
        app.state.reception_ai_worker = asyncio.create_task(run_worker())

    @app.on_event("shutdown")
    async def stop_reception_ai_worker() -> None:
        task = getattr(app.state, 'reception_ai_worker', None)
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.trusted_hosts)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Requested-With"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        if request.url.path.startswith('/api/v1/question-banks/') and request.method in {'POST', 'PUT'}:
            chunks = []
            size = 0
            async for chunk in request.stream():
                size += len(chunk)
                if size > 75_000_000:
                    return JSONResponse(status_code=413, content={'detail': 'Question data exceeds upload limit'})
                chunks.append(chunk)
            request._body = b''.join(chunks)
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if settings.app_env == "production":
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains",
            )
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; "
            "font-src 'self' data:; "
            "connect-src 'self'; "
            "frame-src 'self' blob:; "
            "object-src 'none'; "
            "base-uri 'self'; "
            "frame-ancestors 'none'",
        )
        return response

    app.include_router(auth_router)
    app.include_router(expense_menus_router)
    app.include_router(receptions_router)
    app.include_router(reception_wines_router)
    app.include_router(wildlife_router)
    app.include_router(native_open_router)
    app.include_router(todos_router)
    app.include_router(weekly_router)
    app.include_router(pdf_router)
    app.include_router(python_learning_router)
    app.include_router(python_focus_router)
    app.include_router(quick_links_router)
    app.include_router(digital_projects_router)
    app.include_router(digital_project_outcomes_router)
    app.include_router(construction_units_router)
    app.include_router(project_progress_types_router)
    app.include_router(project_types_router)
    app.include_router(organizations_router)
    app.include_router(roles_router)
    app.include_router(permissions_router)
    app.include_router(personal_plan_router)
    app.include_router(memos_router)
    app.include_router(users_router)
    app.include_router(ai_summary_router)
    app.include_router(work_types_router)
    app.include_router(question_banks_router)
    app.include_router(research_plans_router)

    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        """Return a stable response for unhandled exceptions."""
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "message": "Internal server error",
                "error": str(exc) if settings.debug else "INTERNAL_ERROR",
            },
        )

    @app.get("/health", tags=["system"], summary="Health check")
    async def health_check() -> dict:
        """Return application health."""
        return {"status": "healthy", "version": "2.0.0"}

    images_dir = PROJECT_ROOT / "images"
    if images_dir.exists():
        app.mount("/images", StaticFiles(directory=images_dir), name="images")
    if FRONTEND_ASSETS.exists():
        app.mount("/assets", StaticFiles(directory=FRONTEND_ASSETS), name="frontend-assets")

    @app.get("/", include_in_schema=False)
    async def serve_frontend() -> FileResponse:
        """Serve the frontend entry page."""
        return FileResponse(_frontend_index_path())

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_static(full_path: str) -> FileResponse:
        """Serve built frontend files and support client-side routing refreshes."""
        if full_path.startswith("api"):
            return JSONResponse(status_code=404, content={"detail": "Not Found"})

        frontend_root = FRONTEND_DIST.resolve()
        requested = (frontend_root / full_path).resolve()
        try:
            requested.relative_to(frontend_root)
        except ValueError:
            return JSONResponse(status_code=404, content={"detail": "Not Found"})
        if FRONTEND_DIST.exists() and requested.exists() and requested.is_file():
            return FileResponse(requested)

        return FileResponse(_frontend_index_path())

    return app
