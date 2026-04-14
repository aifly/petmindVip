"""
PetGuard AI - 内存频率限制器

基于 userId 的每日调用次数限制。
"""

import logging
import time
from collections import defaultdict
from datetime import date

import config

logger = logging.getLogger("petguard.ratelimit")

# Structure: { user_id: { "2026-04-11": count } }
_usage: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))


def check_rate_limit(user_id: str) -> tuple[bool, dict]:
    """
    Check if user has remaining quota for today.

    Args:
        user_id: The user's Clerk ID.

    Returns:
        tuple: (allowed, quota_info)
            - allowed: True if the request should be allowed
            - quota_info: dict with 'used', 'limit', 'remaining'
    """
    today = date.today().isoformat()
    limit = config.RATE_LIMIT_DAILY

    used = _usage[user_id][today]
    remaining = max(0, limit - used)
    allowed = used < limit

    return allowed, {
        "used": used,
        "limit": limit,
        "remaining": remaining,
    }


def increment_usage(user_id: str) -> dict:
    """
    Increment the user's usage count for today.

    Args:
        user_id: The user's Clerk ID.

    Returns:
        dict: Updated quota info.
    """
    today = date.today().isoformat()
    limit = config.RATE_LIMIT_DAILY

    _usage[user_id][today] += 1
    used = _usage[user_id][today]
    remaining = max(0, limit - used)

    logger.info(f"Rate limit: user={user_id}, date={today}, used={used}/{limit}")

    return {
        "used": used,
        "limit": limit,
        "remaining": remaining,
    }


def get_quota(user_id: str) -> dict:
    """Get current quota info without incrementing."""
    today = date.today().isoformat()
    limit = config.RATE_LIMIT_DAILY
    used = _usage[user_id][today]
    return {
        "used": used,
        "limit": limit,
        "remaining": max(0, limit - used),
    }


def cleanup_old_days() -> None:
    """Remove usage data older than 7 days to prevent memory leaks."""
    cutoff = date.today()
    from datetime import timedelta
    cutoff -= timedelta(days=7)
    cutoff_str = cutoff.isoformat()

    for user_id in list(_usage.keys()):
        _usage[user_id] = {
            d: c for d, c in _usage[user_id].items() if d >= cutoff_str
        }
        if not _usage[user_id]:
            del _usage[user_id]
