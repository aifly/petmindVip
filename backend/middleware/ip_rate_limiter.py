#!/usr/bin/env python3
"""
PetGuard AI - IP 频率限制器

用于公开接口的反爬保护，防止数据被批量爬取。
"""

import logging
import time
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Optional

logger = logging.getLogger("petguard.ip_ratelimit")

# 配置
RATE_LIMIT_PER_MINUTE = 30  # 每分钟最多 30 次
RATE_LIMIT_PER_HOUR = 500   # 每小时最多 500 次
RATE_LIMIT_PER_DAY = 2000   # 每天最多 2000 次

# 存储: { ip: { "minute": {timestamp: count}, "hour": {timestamp: count}, "day": {timestamp: count} } }
_ip_usage: dict[str, dict[str, dict[int, int]]] = defaultdict(
    lambda: {"minute": {}, "hour": {}, "day": {}}
)

# 最后清理时间
_last_cleanup = time.time()


def _get_time_key(granularity: str) -> int:
    """获取当前时间的关键字（用于分组统计）"""
    now = datetime.now()
    if granularity == "minute":
        return now.year * 1000000 + now.month * 10000 + now.day * 100 + now.hour * 10 + (now.minute // 1)
    elif granularity == "hour":
        return now.year * 10000 + now.month * 100 + now.day * 10 + now.hour
    else:  # day
        return now.year * 10000 + now.month * 100 + now.day


def _cleanup_old_entries() -> None:
    """清理过期数据，防止内存泄漏"""
    global _last_cleanup
    
    now = time.time()
    if now - _last_cleanup < 60:  # 每分钟清理一次
        return
    
    _last_cleanup = now
    
    current_minute = _get_time_key("minute")
    current_hour = _get_time_key("hour")
    current_day = _get_time_key("day")
    
    # 只保留当前时间窗口的数据
    ips_to_remove = []
    for ip, usage in _ip_usage.items():
        # 清理过期的分钟数据（保留最近 5 分钟）
        usage["minute"] = {k: v for k, v in usage["minute"].items() if k >= current_minute - 5}
        # 清理过期的小时数据（保留最近 3 小时）
        usage["hour"] = {k: v for k, v in usage["hour"].items() if k >= current_hour - 3}
        # 清理过期的天数据（保留最近 3 天）
        usage["day"] = {k: v for k, v in usage["day"].items() if k >= current_day - 3}
        
        # 如果所有数据都过期，标记删除
        if not usage["minute"] and not usage["hour"] and not usage["day"]:
            ips_to_remove.append(ip)
    
    for ip in ips_to_remove:
        del _ip_usage[ip]
    
    if ips_to_remove:
        logger.debug(f"Cleaned up {len(ips_to_remove)} inactive IPs")


def check_ip_rate_limit(client_ip: str) -> tuple[bool, dict]:
    """
    检查 IP 是否超过频率限制。
    
    Args:
        client_ip: 客户端 IP 地址
        
    Returns:
        tuple: (allowed, info)
            - allowed: True 如果允许请求
            - info: 包含限制详情的字典
    """
    _cleanup_old_entries()
    
    usage = _ip_usage[client_ip]
    
    minute_key = _get_time_key("minute")
    hour_key = _get_time_key("hour")
    day_key = _get_time_key("day")
    
    # 获取当前使用量
    minute_count = usage["minute"].get(minute_key, 0)
    hour_count = usage["hour"].get(hour_key, 0)
    day_count = usage["day"].get(day_key, 0)
    
    # 检查是否超限
    if minute_count >= RATE_LIMIT_PER_MINUTE:
        return False, {
            "limit": "minute",
            "limit_value": RATE_LIMIT_PER_MINUTE,
            "current": minute_count,
            "reset_in": 60 - datetime.now().second,
            "message": f"请求过于频繁，请 {60 - datetime.now().second} 秒后再试",
        }
    
    if hour_count >= RATE_LIMIT_PER_HOUR:
        return False, {
            "limit": "hour",
            "limit_value": RATE_LIMIT_PER_HOUR,
            "current": hour_count,
            "reset_in": (60 - datetime.now().minute) * 60 + (60 - datetime.now().second),
            "message": "小时请求次数已达上限，请稍后再试",
        }
    
    if day_count >= RATE_LIMIT_PER_DAY:
        return False, {
            "limit": "day",
            "limit_value": RATE_LIMIT_PER_DAY,
            "current": day_count,
            "reset_in": (24 - datetime.now().hour) * 3600,
            "message": "今日请求次数已达上限，请明天再来",
        }
    
    return True, {
        "minute": {"used": minute_count, "limit": RATE_LIMIT_PER_MINUTE},
        "hour": {"used": hour_count, "limit": RATE_LIMIT_PER_HOUR},
        "day": {"used": day_count, "limit": RATE_LIMIT_PER_DAY},
    }


def increment_ip_usage(client_ip: str) -> dict:
    """
    增加 IP 的使用计数。
    
    Args:
        client_ip: 客户端 IP 地址
        
    Returns:
        dict: 更新后的使用量信息
    """
    usage = _ip_usage[client_ip]
    
    minute_key = _get_time_key("minute")
    hour_key = _get_time_key("hour")
    day_key = _get_time_key("day")
    
    usage["minute"][minute_key] = usage["minute"].get(minute_key, 0) + 1
    usage["hour"][hour_key] = usage["hour"].get(hour_key, 0) + 1
    usage["day"][day_key] = usage["day"].get(day_key, 0) + 1
    
    logger.debug(f"IP rate limit: {client_ip} minute={usage['minute'][minute_key]}/{RATE_LIMIT_PER_MINUTE}")
    
    return {
        "minute": {"used": usage["minute"][minute_key], "limit": RATE_LIMIT_PER_MINUTE},
        "hour": {"used": usage["hour"][hour_key], "limit": RATE_LIMIT_PER_HOUR},
        "day": {"used": usage["day"][day_key], "limit": RATE_LIMIT_PER_DAY},
    }


def get_client_ip(request) -> str:
    """
    从请求中获取客户端真实 IP。
    
    支持：
    - X-Forwarded-For（代理/CDN）
    - X-Real-IP（Nginx）
    - 直接连接
    """
    # 优先检查代理头
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        # X-Forwarded-For 可能包含多个 IP，取第一个（原始客户端）
        return forwarded.split(",")[0].strip()
    
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip.strip()
    
    # 直接连接
    if request.client and request.client.host:
        return request.client.host
    
    return "unknown"
