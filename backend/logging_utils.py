from __future__ import annotations

import logging

from backend.config import DEV_COMPONENT_LOGGING

_LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"

if DEV_COMPONENT_LOGGING:
    logging.basicConfig(level=logging.DEBUG, format=_LOG_FORMAT)
else:
    logging.basicConfig(level=logging.INFO, format=_LOG_FORMAT)

# Keep third-party transport logs quiet even when component debug logging is on.
for _noisy_logger_name in (
    "httpx",
    "httpcore",
    "google.genai",
    "urllib3",
):
    logging.getLogger(_noisy_logger_name).setLevel(logging.WARNING)


def get_component_logger(component_name: str) -> logging.Logger:
    """Return a logger configured for a single system component."""
    logger = logging.getLogger(f"pawpal.{component_name}")
    if DEV_COMPONENT_LOGGING:
        logger.setLevel(logging.DEBUG)
    return logger
