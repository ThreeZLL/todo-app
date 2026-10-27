"""应用程序入口，使用 uvicorn 启动 FastAPI 服务。"""

import uvicorn

from backend.core.app import create_app
from backend.core.config import settings

app = create_app()

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=settings.debug,
        log_level="debug" if settings.debug else "info",
        log_config=None,
    )


# 启动后端 cd d:\todo-app ; python main.py
# 启动前端 cd d:\todo-app\frontend ; npm run dev
# 预览网页 http://localhost:5173
