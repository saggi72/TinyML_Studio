"""Logger factory.

Modules must obtain loggers through :func:`get_logger` so that the ``tinyml`` namespace
and its handlers stay under central control.
"""

from __future__ import annotations

import logging

ROOT_LOGGER_NAME = "tinyml"


def get_logger(name: str) -> logging.Logger:
    """Return a logger inside the ``tinyml`` namespace.

    ``name`` may be a short module name (``"project_manager"``) or a dotted name; it is
    always prefixed with ``tinyml.`` unless already prefixed.
    """
    if name == ROOT_LOGGER_NAME or name.startswith(ROOT_LOGGER_NAME + "."):
        return logging.getLogger(name)
    return logging.getLogger(f"{ROOT_LOGGER_NAME}.{name}")
