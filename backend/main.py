"""
PetGuard AI - FastAPI 应用入口

提供健康检查端点、CORS 中间件配置以及宠物食品安全审计 API。
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import config
from api.routes import router as audit_router
from rag.knowledge_manager import KnowledgeManager
from rag.retriever import Retriever
from service.audit_service import AuditService
from utils.logger import default_logger

# ==================== 创建 FastAPI 应用实例 ====================
app = FastAPI(
    title="PetGuard AI",
    description="宠物食品安全智能检测与预警系统",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# ==================== CORS 中间件配置 ====================
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境应限制具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==================== 健康检查端点 ====================
@app.get("/health", tags=["系统"])
async def health_check() -> dict[str, str]:
    """
    健康检查接口。

    用于监控系统和负载均衡器检测服务是否正常运行。

    Returns:
        dict: 包含服务状态的响应。
            - status: "healthy" 表示服务正常。
            - service: 服务名称。
    """
    return {"status": "healthy", "service": "PetGuard AI"}


@app.get("/", tags=["系统"])
async def root() -> dict[str, str]:
    """
    根路径接口。

    Returns:
        dict: 欢迎信息及 API 文档链接。
    """
    return {
        "message": "Welcome to PetGuard AI",
        "docs": "/docs",
        "health": "/health",
    }


# ==================== 注册审计路由 ====================
app.include_router(audit_router)
default_logger.info("审计路由已注册，前缀: /api")


# ==================== 应用生命周期事件 ====================
@app.on_event("startup")
async def on_startup() -> None:
    """
    应用启动时的初始化逻辑。

    执行以下步骤：
    1. 构建知识库（从黑名单数据生成向量并存储到 ChromaDB）
    2. 初始化 RAG 检索器
    3. 初始化审计服务并注入到 API 路由模块
    """
    default_logger.info("PetGuard AI 服务启动，开始初始化...")

    try:
        # 第一步：构建知识库
        default_logger.info("正在构建知识库...")
        km = KnowledgeManager(config.CHROMA_DB_PATH)
        km.build_knowledge_base(config.BLACKLIST_DATA_PATH)
        default_logger.info("知识库构建完成")

        # 第二步：初始化检索器
        default_logger.info("正在初始化 RAG 检索器...")
        retriever = Retriever(config.CHROMA_DB_PATH)
        default_logger.info("RAG 检索器初始化完成")

        # 第三步：初始化审计服务并注入到路由模块
        default_logger.info("正在初始化审计服务...")
        audit_svc = AuditService(retriever)

        # 将审计服务实例注入到 api.routes 模块
        import api.routes
        api.routes.audit_service = audit_svc
        default_logger.info("审计服务初始化完成并已注入路由模块")

    except Exception as e:
        default_logger.error(f"服务启动初始化失败: {e}")
        raise


@app.on_event("shutdown")
async def on_shutdown() -> None:
    """应用关闭时的清理逻辑。"""
    default_logger.info("PetGuard AI 服务关闭")


# ==================== 开发模式启动入口 ====================
if __name__ == "__main__":
    import uvicorn

    default_logger.info("以开发模式启动 PetGuard AI...")
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )
