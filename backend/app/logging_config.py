"""
SafeRAG Logging Configuration.

Configures Loguru for structured console and file logging.
"""

import sys
from pathlib import Path

from loguru import logger


def setup_logging(
    log_dir: Path = Path("logs"),
    log_level: str = "INFO",
    log_rotation: str = "10 MB",
    log_retention: str = "7 days",
) -> None:
    """
    Configure Loguru logger with console and file sinks.

    Args:
        log_dir: Directory for log files.
        log_level: Minimum log level.
        log_rotation: When to rotate log files.
        log_retention: How long to keep old log files.
    """
    # Remove default handler
    logger.remove()

    # Console handler — human-readable
    logger.add(
        sys.stderr,
        level=log_level,
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
            "<level>{message}</level>"
        ),
        colorize=True,
    )

    # Ensure log directory exists
    log_dir.mkdir(parents=True, exist_ok=True)

    # Security audit file handler — structured security event logs
    logger.add(
        log_dir / "security_{time:YYYY-MM-DD}.log",
        level="INFO",
        format=(
            "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {message}"
        ),
        filter=lambda record: record["extra"].get("security", False),
        rotation=log_rotation,
        retention=log_retention,
        encoding="utf-8",
    )

    # File handler — structured JSON-like for production analysis
    logger.add(
        log_dir / "saferag_{time:YYYY-MM-DD}.log",
        level=log_level,
        format=(
            "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | "
            "{name}:{function}:{line} | {message}"
        ),
        filter=lambda record: not record["extra"].get("security", False),
        rotation=log_rotation,
        retention=log_retention,
        encoding="utf-8",
    )

    # Error-only file handler
    logger.add(
        log_dir / "errors_{time:YYYY-MM-DD}.log",
        level="ERROR",
        format=(
            "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | "
            "{name}:{function}:{line} | {message}"
        ),
        rotation=log_rotation,
        retention=log_retention,
        encoding="utf-8",
    )

    logger.info("Logging configured successfully")
