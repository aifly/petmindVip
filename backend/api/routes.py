"""
PetGuard AI - API 路由模块

提供宠物食品安全审计相关的 HTTP 接口，包括图片上传审计、健康检查和知识库查询。
"""

import base64
import json
import logging
import time
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, Request

from middleware.auth import verify_clerk_token
from middleware.rate_limiter import check_rate_limit, increment_usage, get_quota
from middleware.ip_rate_limiter import check_ip_rate_limit
from utils.structured_logger import log_audit_event

logger = logging.getLogger("petguard")

# ==================== 路由器配置 ====================
router = APIRouter(prefix="/api", tags=["audit"])

# ==================== 全局服务实例 ====================
audit_service = None


# ==================== 认证依赖 ====================
async def get_current_user(request: Request) -> str:
    """
    从请求头中提取并验证 Clerk JWT token，返回 user_id。

    Raises:
        HTTPException: 401 if authentication fails.
    """
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="请先登录后再进行检测",
        )

    token = auth_header[7:]  # Remove "Bearer " prefix

    try:
        payload = await verify_clerk_token(token)
        user_id = payload.get("sub", "")
        if not user_id:
            raise HTTPException(status_code=401, detail="无效的用户凭证")
        return user_id
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e)) from e


@router.post("/audit")
async def audit_pet_food(
    image: UploadFile = File(...),
    user_id: str = Depends(get_current_user),
) -> dict[str, Any]:
    """
    上传宠物食品成分标签图片进行安全审计（需要登录）。
    """
    # 检查审计服务是否已初始化
    if audit_service is None:
        logger.error("审计服务未初始化")
        raise HTTPException(status_code=503, detail="审计服务尚未就绪，请稍后重试")

    # 检查频率限制
    allowed, quota_info = check_rate_limit(user_id)
    if not allowed:
        logger.warning(f"用户 {user_id} 超出频率限制")
        raise HTTPException(
            status_code=429,
            detail="今日免费额度已用完，明天再来吧！",
            headers={"X-RateLimit-Remaining": "0"},
        )

    # 验证文件类型
    allowed_types: list[str] = ["image/jpeg", "image/png", "image/jpg"]
    if image.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件类型: {image.content_type}，请上传 JPEG 或 PNG 图片",
        )

    start_time = time.time()

    try:
        logger.info(f"用户 {user_id} 发起审计请求，文件: {image.filename}")
        image_bytes: bytes = await image.read()
        image_base64: str = base64.b64encode(image_bytes).decode("utf-8")

        log_audit_event(
            user_id=user_id,
            event_type="audit_start",
            file_size=len(image_bytes),
        )

        # 调用审计服务
        report: dict[str, Any] = await audit_service.analyze_image(image_base64)

        # 增加使用计数
        new_quota = increment_usage(user_id)

        duration_ms = int((time.time() - start_time) * 1000)

        # 记录审计完成日志
        log_audit_event(
            user_id=user_id,
            event_type="audit_complete",
            risk_level=report.get("risk_level", ""),
            risk_score=report.get("risk_score", 0),
            detected_brand=report.get("detected_brand", ""),
            file_size=len(image_bytes),
            duration_ms=duration_ms,
        )

        # 在返回的报告中附加额度信息
        report["quota"] = new_quota
        report["user_id"] = user_id

        logger.info(f"用户 {user_id} 审计完成，风险: {report.get('risk_level')}, 耗时: {duration_ms}ms")
        return report

    except HTTPException:
        raise
    except ValueError as e:
        log_audit_event(user_id=user_id, event_type="audit_error", error=str(e))
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        duration_ms = int((time.time() - start_time) * 1000)
        log_audit_event(
            user_id=user_id,
            event_type="audit_error",
            error=str(e),
            duration_ms=duration_ms,
        )
        logger.error(f"用户 {user_id} 审计失败: {e}")
        raise HTTPException(status_code=500, detail=f"审计处理失败: {str(e)}") from e


@router.get("/quota")
async def get_user_quota(
    user_id: str = Depends(get_current_user),
) -> dict[str, Any]:
    """获取当前用户的检测额度信息。"""
    return get_quota(user_id)


@router.get("/health")
async def health_check() -> dict[str, str]:
    """API 健康检查（无需认证）。"""
    return {"status": "ok", "service": "PetGuard AI"}


@router.get("/knowledge/{index}")
async def get_knowledge_record(request: Request, index: int):
    """获取单条知识库记录（无需认证），用于真相详情页直接访问。"""
    import config

    blacklist_path = Path(config.BLACKLIST_DATA_PATH)
    if not blacklist_path.exists():
        raise HTTPException(status_code=404, detail="数据文件不存在")

    with open(blacklist_path, "r", encoding="utf-8") as f:
        all_records: list[dict] = json.load(f)

    if index < 0 or index >= len(all_records):
        raise HTTPException(status_code=404, detail="记录不存在")

    r = all_records[index]
    # 中文化
    zh_fields = ["title", "description", "violation_ingredient", "product_line", "company", "affected_species", "data_source"]
    display = dict(r)
    for field in zh_fields:
        zh_key = f"{field}_zh"
        if zh_key in r and r[zh_key]:
            display[field] = r[zh_key]

    display["total"] = len(all_records)
    return display


@router.get("/knowledge")
async def get_knowledge_base(
    request: Request,
    source: str = Query("", description="按数据来源过滤"),
    risk_level: str = Query("", description="按风险等级过滤"),
    keyword: str = Query("", description="按关键词搜索"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
) -> dict[str, Any]:
    """查询知识库（无需认证）。"""
    # IP 频率限制
    client_ip = request.client.host
    allowed, rate_info = check_ip_rate_limit(client_ip)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=f"请求过于频繁，请 {rate_info['reset_in']} 秒后再试",
        )
    
    import config

    blacklist_path = Path(config.BLACKLIST_DATA_PATH)
    if not blacklist_path.exists():
        return {"records": [], "total": 0, "page": page, "page_size": page_size, "sources": {}}

    with open(blacklist_path, "r", encoding="utf-8") as f:
        all_records: list[dict] = json.load(f)

    # 过滤
    filtered = all_records
    if source:
        filtered = [r for r in filtered if source.upper() in r.get("data_source", "").upper()]
    if risk_level:
        filtered = [r for r in filtered if r.get("risk_level", "").lower() == risk_level.lower()]
    if keyword:
        kw = keyword.lower()
        filtered = [
            r for r in filtered
            if kw in r.get("violation_ingredient", "").lower()
            or kw in r.get("violation_ingredient_zh", "").lower()
            or kw in r.get("brand", "").lower()
            or kw in r.get("product_line", "").lower()
            or kw in r.get("product_line_zh", "").lower()
            or kw in r.get("description", "").lower()
            or kw in r.get("description_zh", "").lower()
            or kw in r.get("company", "").lower()
            or kw in r.get("company_zh", "").lower()
        ]

    # 统计
    sources: dict[str, int] = {}
    for r in all_records:
        s = r.get("data_source", "未知")
        sources[s] = sources.get(s, 0) + 1

    # 分页
    total = len(filtered)
    start = (page - 1) * page_size
    end = start + page_size
    page_records = filtered[start:end]

    # 中文化
    zh_fields = ["title", "description", "violation_ingredient", "product_line", "company", "affected_species", "data_source"]
    display_records = []
    for r in page_records:
        display = dict(r)
        for field in zh_fields:
            zh_val = r.get(f"{field}_zh")
            if zh_val:
                display[field] = zh_val
        display_records.append(display)

    return {
        "records": display_records,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
        "sources": sources,
    }
