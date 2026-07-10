"""应用配置模块，使用 Pydantic Settings 从环境变量读取配置。"""

from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """应用全局配置。

    所有配置项均从 .env 文件或系统环境变量读取，禁止硬编码。
    """

    # 数据库配置
    db_host: str = "localhost"
    db_port: int = 3306
    db_user: str = "root"
    db_password: str = ""
    db_name: str = "todo_app"

    # DeepSeek API
    deepseek_api_key: str = ""
    deepseek_api_url: str = "https://api.deepseek.com/chat/completions"

    # 应用配置
    app_env: Literal["development", "test", "production"] = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    debug: bool = False
    allowed_origins: str = "http://localhost:5173"
    allowed_hosts: str = "localhost,127.0.0.1"
    enable_api_docs: bool = False
    upload_dir: str = "uploads"  # 附件存储目录（相对项目根目录）
    max_upload_size_mb: int = 50
    max_conversion_concurrency: int = 2  # 单个附件最大大小（MB）

    # 认证配置
    secret_key: str = "change-me-in-production"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    refresh_cookie_name: str = "todo_refresh_token"
    auth_cookie_secure: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    @property
    def database_url(self) -> str:
        """构建异步数据库连接 URL。"""
        return (
            f"mysql+aiomysql://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
            f"?charset=utf8mb4"
        )

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

    @property
    def trusted_hosts(self) -> list[str]:
        return [host.strip() for host in self.allowed_hosts.split(",") if host.strip()]

    @property
    def uses_default_secret(self) -> bool:
        weak_values = {"", "change-me-in-production", "your_secret_key_here"}
        return self.secret_key in weak_values or len(self.secret_key) < 32

    def validate_security_configuration(self) -> None:
        """Reject unsafe settings when the application runs in production."""
        if self.app_env != "production":
            return

        errors: list[str] = []
        if self.debug:
            errors.append("DEBUG must be false")
        if self.enable_api_docs:
            errors.append("ENABLE_API_DOCS must be false")
        if self.uses_default_secret:
            errors.append("SECRET_KEY must be at least 32 characters and non-default")
        if not self.auth_cookie_secure:
            errors.append("AUTH_COOKIE_SECURE must be true")
        if not self.cors_origins or "*" in self.cors_origins:
            errors.append("ALLOWED_ORIGINS must be a non-empty allowlist without wildcards")
        if not self.trusted_hosts or "*" in self.trusted_hosts:
            errors.append("ALLOWED_HOSTS must be a non-empty allowlist without wildcards")
        if errors:
            raise RuntimeError("Unsafe production configuration: " + "; ".join(errors))

settings = Settings()
