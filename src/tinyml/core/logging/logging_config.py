"""Logging setup: console + rotating file handlers.

The GUI receives log records through a dedicated handler that forwards records to the
event bus as ``log.message`` events (see ``gui.main_window.event_bridge``).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from logging.handlers import RotatingFileHandler
from pathlib import Path

from tinyml.core.logging.logger import ROOT_LOGGER_NAME

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


@dataclass(frozen=True)
class LoggingConfig:
    """Logging configuration values."""

    level: int = logging.INFO
    log_dir: Path | None = None
    file_name: str = "tinyml_studio.log"
    max_bytes: int = 5 * 1024 * 1024
    backup_count: int = 5
    console: bool = True


class EventBusLogHandler(logging.Handler):
    """Forwards log records to a callback (used to surface logs in the GUI)."""

    def __init__(self, callback) -> None:  # noqa: ANN001 - callable(levelname, message)
        super().__init__()
        self._callback = callback

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self._callback(record.levelname, self.format(record))
        except Exception:  # noqa: BLE001 - logging must never raise into callers
            self.handleError(record)


def setup_logging(config: LoggingConfig | None = None) -> logging.Logger:
    """Configure the ``tinyml`` logger namespace. Idempotent."""
    config = config or LoggingConfig()
    logger = logging.getLogger(ROOT_LOGGER_NAME)
    logger.setLevel(config.level)
    logger.propagate = False

    # Remove handlers previously installed by this function (idempotent re-setup).
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()

    formatter = logging.Formatter(LOG_FORMAT, DATE_FORMAT)

    if config.console:
        console = logging.StreamHandler()
        console.setFormatter(formatter)
        logger.addHandler(console)

    if config.log_dir is not None:
        config.log_dir.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            config.log_dir / config.file_name,
            maxBytes=config.max_bytes,
            backupCount=config.backup_count,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger
