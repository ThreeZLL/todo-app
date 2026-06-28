"""FastAPI 应用工厂模块，集中注册路由、中间件和异常处理器。"""

import asyncio
import logging
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.api.v1.endpoints.ai_weekly_summary import router as ai_summary_router
from backend.api.v1.endpoints.auth import router as auth_router
from backend.api.v1.endpoints.organizations import router as organizations_router
from backend.api.v1.endpoints.pdf_tools import router as pdf_router
from backend.api.v1.endpoints.permissions import router as permissions_router
from backend.api.v1.endpoints.quick_links import router as quick_links_router
from backend.api.v1.endpoints.roles import router as roles_router
from backend.api.v1.endpoints.todos import router as todos_router
from backend.api.v1.endpoints.todos import weekly_router
from backend.api.v1.endpoints.users import router as users_router
from backend.api.v1.endpoints.work_types import router as work_types_router
from backend.core.config import settings
from backend.core.migrations import ensure_task_management_schema

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"
FRONTEND_INDEX = FRONTEND_DIST / "index.html"
FRONTEND_ASSETS = FRONTEND_DIST / "assets"
LEGACY_INDEX = PROJECT_ROOT / "index.html"


def _frontend_index_path() -> Path:
    """优先返回构建后的前端入口，兼容旧版根目录 index.html。"""
    if FRONTEND_INDEX.exists():
        return FRONTEND_INDEX
    return LEGACY_INDEX


def create_app() -> FastAPI:
    """创建并配置 FastAPI 应用实例。

    Returns:
        配置完成的 FastAPI 应用。
    """
    app = FastAPI(
        title="Todo App API",
        description="待办事项管理系统 API，支持任务管理、进度跟踪和 AI 周报生成。",
        version="2.0.0",
        docs_url="/api/docs" if (settings.debug or settings.enable_api_docs) else None,
        redoc_url="/api/redoc" if (settings.debug or settings.enable_api_docs) else None,
    )

    @app.on_event("startup")
    async def run_startup_migrations() -> None:
        """执行轻量迁移，但不阻塞验证码、登录等基础页面启动。"""
        if not settings.debug and settings.uses_default_secret:
            raise RuntimeError("SECRET_KEY must be changed to a strong random value before production startup")
        try:
            await asyncio.wait_for(ensure_task_management_schema(), timeout=8)
        except Exception as exc:  # pragma: no cover - 启动环境问题只记录，不阻断应用
            logger.warning("启动迁移未完成，应用继续启动：%s", exc)

    # ===== 中间件注册（外到内） =====
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if settings.debug else settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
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

    # ===== 路由注册 =====
    # 认证路由（无需鉴权）
    app.include_router(auth_router)
    # 业务路由（需鉴权）
    app.include_router(todos_router)
    app.include_router(weekly_router)
    app.include_router(pdf_router)
    app.include_router(quick_links_router)
    # RBAC 管理路由（需鉴权 + 权限校验）
    app.include_router(organizations_router)
    app.include_router(roles_router)
    app.include_router(permissions_router)
    app.include_router(users_router)
    app.include_router(ai_summary_router)
    app.include_router(work_types_router)

    # ===== 全局异常处理 =====
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        """捕获未处理异常，返回统一格式错误响应。"""
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "message": "服务器内部错误",
                "error": str(exc) if settings.debug else "INTERNAL_ERROR",
            },
        )

    # ===== 健康检查 =====
    @app.get("/health", tags=["系统"], summary="健康检查")
    async def health_check() -> dict:
        """返回服务健康状态。"""
        return {"status": "healthy", "version": "2.0.0"}

    # ===== 静态文件 & 前端入口 =====
    images_dir = PROJECT_ROOT / "images"
    if images_dir.exists():
        app.mount("/images", StaticFiles(directory=images_dir), name="images")
    if FRONTEND_ASSETS.exists():
        app.mount("/assets", StaticFiles(directory=FRONTEND_ASSETS), name="frontend-assets")

    @app.get("/", include_in_schema=False)
    async def serve_frontend() -> FileResponse:
        """服务前端入口页面。"""
        return FileResponse(_frontend_index_path())

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_static(full_path: str) -> FileResponse:
        """服务前端静态文件，支持前端路由刷新。"""
        if full_path.startswith("api"):
            return JSONResponse(status_code=404, content={"detail": "Not Found"})

        requested = FRONTEND_DIST / full_path
        if FRONTEND_DIST.exists() and requested.exists() and requested.is_file():
            return FileResponse(requested)

        return FileResponse(_frontend_index_path())

    return app
