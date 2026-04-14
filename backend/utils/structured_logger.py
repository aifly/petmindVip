"""
PetGuard AI - 结构化审计日志

记录每次检测的关键信息，便于后续分析。
"""

import json
import logging
import os
from datetime import datetime
from pathlib import Path

AUDIT_LOG_DIR = Path(os.getenv("AUDIT_LOG_DIR", "./data"))
AUDIT_LOG_FILE = AUDIT_LOG_DIR / "audit_events.jsonl"

logger = logging.getLogger("petguard.audit")


def log_audit_event(
    user_id: str,
    event_type: str,
    risk_level: str = "",
    risk_score: int = 0,
    detected_brand: str = "",
    file_size: int = 0,
    duration_ms: int = 0,
    error: str = "",
    extra: dict | None = None,
) -> None:
    """
    Log a structured audit event as a JSON line.

    Args:
        user_id: The user's Clerk ID.
        event_type: Event type (audit_start, audit_complete, audit_error).
        risk_level: Detected risk level (safe, warning, danger).
        risk_score: Numeric risk score (0-100).
        detected_brand: Detected brand/product name.
        file_size: Uploaded image size in bytes.
        duration_ms: Processing duration in milliseconds.
        error: Error message if any.
        extra: Additional data.
    """
    event = {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "user_id": user_id,
        "event_type": event_type,
        "risk_level": risk_level,
        "risk_score": risk_score,
        "detected_brand": detected_brand,
        "file_size": file_size,
        "duration_ms": duration_ms,
        "error": error,
    }

    if extra:
        event.update(extra)

    # Append to JSONL file
    try:
        AUDIT_LOG_DIR.mkdir(parents=True, exist_ok=True)
        with open(AUDIT_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
    except Exception as e:
        logger.error(f"Failed to write audit log: {e}")

    # Also log to standard logger
    logger.info(f"AUDIT: {event_type} | user={user_id} | risk={risk_level} | score={risk_score}")
