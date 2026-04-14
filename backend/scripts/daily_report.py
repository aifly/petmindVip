#!/usr/bin/env python3
"""
PetGuard AI - 每日数据报告

汇总 Clerk 用户数据 + 后端审计日志 + PostHog 数据。
通过 cron 每天定时执行，结果保存到 data/daily_reports/ 目录。
"""

import json
import logging
import os
from datetime import datetime, date
from pathlib import Path

import httpx

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s")
logger = logging.getLogger("daily_report")

CLERK_SECRET_KEY = os.environ.get(
    "CLERK_SECRET_KEY", "sk_test_SZMttfxPhMxoDXuo2DuAhcsSyKOA3donxec9JKqmPb"
)
POSTHOG_API_KEY = os.environ.get(
    "POSTHOG_API_KEY", "phc_uD7wgSFMDVkNq5WBrLi89qDPjxSuxMxDenGFCtuszURS"
)
POSTHOG_HOST = "https://us.i.posthog.com"
AUDIT_LOG = Path(os.environ.get("AUDIT_LOG_DIR", "./data")) / "audit_events.jsonl"
REPORT_DIR = Path(os.environ.get("REPORT_DIR", "./data/daily_reports"))
REPORT_DIR.mkdir(parents=True, exist_ok=True)


def get_clerk_users() -> dict:
    """从 Clerk 获取用户统计"""
    try:
        with httpx.Client(timeout=30.0) as client:
            resp = client.get(
                "https://api.clerk.com/v1/users",
                headers={
                    "Authorization": f"Bearer {CLERK_SECRET_KEY}",
                    "Content-Type": "application/json",
                },
                params={"limit": 200},
            )
            if resp.status_code == 200:
                users = resp.json()
                if isinstance(users, dict):
                    users = users.get("data", [])
                total = len(users)
                today_users = []
                for u in users:
                    created = u.get("created_at", 0)
                    created_date = datetime.fromtimestamp(created / 1000).date() if created else None
                    if created_date == date.today():
                        today_users.append(u.get("email_addresses", [{}])[0].get("email_address", "?"))
                return {
                    "total_users": total,
                    "new_users_today": len(today_users),
                    "new_users_list": today_users,
                }
    except Exception as e:
        logger.error(f"Clerk API 失败: {e}")
    return {"total_users": 0, "new_users_today": 0, "new_users_list": []}


def get_audit_stats() -> dict:
    """从审计日志获取检测统计"""
    stats = {
        "total_analyses": 0,
        "today_analyses": 0,
        "today_errors": 0,
        "risk_distribution": {"safe": 0, "warning": 0, "danger": 0},
        "top_users": {},
    }

    if not AUDIT_LOG.exists():
        return stats

    try:
        with open(AUDIT_LOG, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue

                stats["total_analyses"] += 1

                # Parse timestamp
                ts = event.get("timestamp", "")
                event_date = None
                if ts:
                    try:
                        event_date = datetime.fromisoformat(ts.replace("Z", "")).date()
                    except ValueError:
                        pass

                if event_date == date.today():
                    stats["today_analyses"] += 1
                    if event.get("event_type") == "audit_error":
                        stats["today_errors"] += 1

                    # Risk distribution
                    risk = event.get("risk_level", "")
                    if risk in stats["risk_distribution"]:
                        stats["risk_distribution"][risk] += 1

                    # Per-user count
                    uid = event.get("user_id", "unknown")
                    if event.get("event_type") == "audit_complete":
                        stats["top_users"][uid] = stats["top_users"].get(uid, 0) + 1

    except Exception as e:
        logger.error(f"读取审计日志失败: {e}")

    return stats


def get_posthog_stats() -> dict:
    """从 PostHog 获取访问统计"""
    try:
        with httpx.Client(timeout=30.0) as client:
            resp = client.get(
                f"{POSTHOG_HOST}/api/projects/@current/insights/trend/",
                headers={"Authorization": f"Bearer {POSTHOG_API_KEY}"},
                params={
                    "insight": "TRENDS",
                    "display": "BoldNumber",
                    "events": json.dumps([{"id": "$pageview", "name": "Pageview", "type": "events", "math": "total"}]),
                    "date_from": date.today().isoformat(),
                    "date_to": date.today().isoformat(),
                },
            )
            if resp.status_code == 200:
                data = resp.json()
                return {"today_pageviews": data.get("result", [0, 0])[1] if data.get("result") else 0}
    except Exception as e:
        logger.debug(f"PostHog API 跳过: {e}")
    return {"today_pageviews": -1}


def generate_report() -> str:
    """生成每日报告"""
    today = date.today().isoformat()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    clerk = get_clerk_users()
    audit = get_audit_stats()
    posthog = get_posthog_stats()

    report = f"""# 📊 PetGuard AI 每日数据报告

**日期：** {today}
**生成时间：** {now}

---

## 👥 用户数据

| 指标 | 数值 |
|------|------|
| 累计注册用户 | {clerk['total_users']} |
| 今日新增用户 | {clerk['new_users_today']} |
"""

    if clerk["new_users_list"]:
        report += "\n今日新注册：\n"
        for email in clerk["new_users_list"]:
            report += f"- {email}\n"

    report += f"""
## 🔍 检测数据

| 指标 | 数值 |
|------|------|
| 累计检测次数 | {audit['total_analyses']} |
| 今日检测次数 | {audit['today_analyses']} |
| 今日检测失败 | {audit['today_errors']} |

### 风险分布（全部时间）
- 🟢 安全: {audit['risk_distribution']['safe']}
- 🟡 需关注: {audit['risk_distribution']['warning']}
- 🔴 高风险: {audit['risk_distribution']['danger']}
"""

    if posthog["today_pageviews"] >= 0:
        report += f"""
## 📈 访问数据

| 指标 | 数值 |
|------|------|
| 今日页面访问 | {posthog['today_pageviews']} |
"""

    report += f"""
---

> 🤖 由 PetGuard AI 自动生成 | petmind.vip
"""

    return report


def main():
    logger.info("开始生成每日报告...")
    report = generate_report()

    # Save markdown
    today = date.today().isoformat()
    md_path = REPORT_DIR / f"report_{today}.md"
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(report)
    logger.info(f"报告已保存: {md_path}")

    # Print to stdout
    print("\n" + report)


if __name__ == "__main__":
    main()
