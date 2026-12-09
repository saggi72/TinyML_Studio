"""Unit tests for the logging system."""

from __future__ import annotations

import logging
from pathlib import Path

from tinyml.core.logging.logger import get_logger
from tinyml.core.logging.logging_config import EventBusLogHandler, LoggingConfig, setup_logging


def test_get_logger_uses_namespace() -> None:
    assert get_logger("demo").name == "tinyml.demo"
    assert get_logger("tinyml.demo").name == "tinyml.demo"


def test_setup_logging_writes_file(tmp_path: Path) -> None:
    logger = setup_logging(LoggingConfig(log_dir=tmp_path, console=False))

    logger.info("hello file")

    log_file = tmp_path / "tinyml_studio.log"
    assert log_file.is_file()
    assert "hello file" in log_file.read_text(encoding="utf-8")


def test_setup_logging_is_idempotent(tmp_path: Path) -> None:
    setup_logging(LoggingConfig(log_dir=tmp_path, console=False))
    logger = setup_logging(LoggingConfig(log_dir=tmp_path, console=False))

    logger.info("once")

    content = (tmp_path / "tinyml_studio.log").read_text(encoding="utf-8")
    assert content.count("once") == 1


def test_exception_logging(tmp_path: Path) -> None:
    logger = setup_logging(LoggingConfig(log_dir=tmp_path, console=False))

    try:
        raise ValueError("expected")
    except ValueError:
        logger.exception("caught error")

    content = (tmp_path / "tinyml_studio.log").read_text(encoding="utf-8")
    assert "caught error" in content
    assert "ValueError: expected" in content


def test_event_bus_log_handler_forwards_records() -> None:
    received: list[tuple[str, str]] = []
    handler = EventBusLogHandler(lambda level, message: received.append((level, message)))
    logger = logging.getLogger("tinyml.test_handler")
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

    try:
        logger.warning("forwarded")
    finally:
        logger.removeHandler(handler)

    assert received and received[0][0] == "WARNING"
    assert "forwarded" in received[0][1]
