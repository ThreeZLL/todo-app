"""Application settings loaded from environment variables."""
from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict
class Settings(BaseSettings):
    db_host: str = "localhost"
    db_port: int = 3306
    db_user: str = "root"
    db_password: str = ""
    db_name: str = "todo_app"
    deepseek_api_key: str = ""
    deepseek_api_url: str = "https://api.deepseek.com/chat/completions"
    menu_recognition_model: str = "deepseek-flash"
    reception_ai_review_model: str = "deepseek-flash"
    reception_ai_timeout: int = 120
    reception_ai_max_input_chars: int = 180000
    reception_ai_concurrency: int = 2
    app_env: Literal["development", "test", "production"] = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    debug: bool = False
    log_dir: str = "logs"
    allowed_origins: str = "http://localhost:5173"
    allowed_hosts: str = "localhost,127.0.0.1"
    enable_api_docs: bool = False
    upload_dir: str = "uploads"
    max_upload_size_mb: int = 200
    max_conversion_concurrency: int = 2
    secret_key: str = "change-me-in-production"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    refresh_cookie_name: str = "todo_refresh_token"
    auth_cookie_secure: bool = False
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", case_sensitive=False)
    @property
    def database_url(self) -> str:
        return f"mysql+aiomysql://{self.db_user}:{self.db_password}@{self.db_host}:{self.db_port}/{self.db_name}?charset=utf8mb4"
    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]
    @property
    def trusted_hosts(self) -> list[str]:
        return [host.strip() for host in self.allowed_hosts.split(",") if host.strip()]
    @property
    def uses_default_secret(self) -> bool:
        return self.secret_key in {"", "change-me-in-production", "your_secret_key_here"} or len(self.secret_key) < 32
    def validate_security_configuration(self) -> None:
        if self.app_env != "production": return
        errors: list[str] = []
        if self.debug: errors.append("DEBUG must be false")
        if self.enable_api_docs: errors.append("ENABLE_API_DOCS must be false")
        if self.uses_default_secret: errors.append("SECRET_KEY must be at least 32 characters and non-default")
        if not self.auth_cookie_secure: errors.append("AUTH_COOKIE_SECURE must be true")
        if not self.cors_origins or "*" in self.cors_origins: errors.append("ALLOWED_ORIGINS must be a non-empty allowlist without wildcards")
        if not self.trusted_hosts or "*" in self.trusted_hosts: errors.append("ALLOWED_HOSTS must be a non-empty allowlist without wildcards")
        if errors: raise RuntimeError("Unsafe production configuration: " + "; ".join(errors))
settings = Settings()
