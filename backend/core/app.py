"""FastAPI 应用工厂模块，集中注册路由、中间件和异常处理器。"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.api.v1.endpoints.todos import router as todos_router
from backend.api.v1.endpoints.todos import weekly_router
from backend.core.config import settings


def create_app() -> FastAPI:
    """创建并配置 FastAPI 应用实例。

    Returns:
        配置完成的 FastAPI 应用。
    """
    app = FastAPI(
        title="Todo App API",
        description="待办事项管理系统 API，支持任务管理、进度跟踪和 AI 周报生成。",
        version="2.0.0",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
    )

    # ===== 中间件注册（外到内） =====
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if settings.debug else ["http://localhost:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ===== 路由注册 =====
    app.include_router(todos_router)
    app.include_router(weekly_router)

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
    # 挂载前端静态资源（重构后前端在 frontend/dist/）
    # 开发阶段先继续服务原有前端文件
    app.mount("/images", StaticFiles(directory="images"), name="images")

    @app.get("/", include_in_schema=False)
    async def serve_frontend() -> FileResponse:
        """服务前端入口页面。"""
        return FileResponse("index.html")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_static(full_path: str) -> FileResponse:
        """服务前端静态文件。"""
        import os
        if os.path.exists(full_path) and not full_path.startswith("api"):
            return FileResponse(full_path)
        return FileResponse("index.html")

    return app
