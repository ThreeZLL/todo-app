"""Application logging configuration with permanent daily log rotation."""

import logging
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path

from backend.core.config import settings

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FILE_HANDLER_NAME = "todo-app-file"
LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"


def _log_file_path() -> Path:
    """Return the application log file path and create its parent directory."""
    log_dir = Path(settings.log_dir)
    if not log_dir.is_absolute():
        log_dir = PROJECT_ROOT / log_dir
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir / "app.log"


def configure_logging() -> None:
    """Send application, Uvicorn, and SQLAlchemy logs to console and daily files.

    ``backupCount=0`` intentionally retains every rotated daily file. Log retention is
    therefore managed explicitly by operators rather than deleting historical logs.
    """
    root_logger = logging.getLogger()
    if any(handler.get_name() == FILE_HANDLER_NAME for handler in root_logger.handlers):
        return

    log_level = logging.DEBUG if settings.debug else logging.INFO
    formatter = logging.Formatter(LOG_FORMAT)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    file_handler = TimedRotatingFileHandler(
        _log_file_path(),
        when="midnight",
        interval=1,
        backupCount=0,
        encoding="utf-8",
    )
    file_handler.set_name(FILE_HANDLER_NAME)
    file_handler.setFormatter(formatter)

    root_logger.setLevel(log_level)
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)

    for logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access", "sqlalchemy.engine.Engine"):
        logger = logging.getLogger(logger_name)
        logger.handlers.clear()
        logger.setLevel(log_level)
        logger.propagate = True
