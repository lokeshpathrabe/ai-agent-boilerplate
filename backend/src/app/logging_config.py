import logging
import os
import sys
from logging.config import dictConfig


class RenameUvicornErrorFilter(logging.Filter):
    """uvicorn logs lifespan messages on a logger called `uvicorn.error` — rename it for display."""

    def filter(self, record: logging.LogRecord) -> bool:
        if record.name == "uvicorn.error":
            record.name = "uvicorn"
        return True


def setup_logging() -> None:
    log_level = os.getenv("LOG_LEVEL", "INFO").upper()

    config: dict = {
        "version": 1,
        "disable_existing_loggers": False,
        "filters": {
            "rename_uvicorn_error": {
                "()": "src.app.logging_config.RenameUvicornErrorFilter",
            },
        },
        "formatters": {
            "default": {
                "format": "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
                "datefmt": "%Y-%m-%d %H:%M:%S",
            },
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "stream": sys.stdout,
                "formatter": "default",
                "level": log_level,
                "filters": ["rename_uvicorn_error"],
            },
        },
        "loggers": {
            "": {
                "handlers": ["console"],
                "level": log_level,
                "propagate": False,
            },
            "uvicorn": {"handlers": ["console"], "level": log_level, "propagate": False},
            "uvicorn.error": {"handlers": ["console"], "level": log_level, "propagate": False},
            "uvicorn.access": {"handlers": ["console"], "level": log_level, "propagate": False},
        },
    }

    dictConfig(config)
    logging.getLogger(__name__).debug("logging configured at level %s", log_level)
