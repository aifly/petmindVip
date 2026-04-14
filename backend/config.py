"""
PetGuard AI - 配置模块

集中管理所有配置项，包括 API 密钥、模型参数、数据库路径等。
"""

import os

# ==================== 智谱 API 配置 ====================
ZHIPU_API_KEY: str = "3742815a589f43a3a64c246a89409eaa.VyY6vmgf5MgRsLwe"
ZHIPU_API_URL: str = "https://open.bigmodel.cn/api/paas/v4"

# ==================== 模型配置 ====================
EMBEDDING_MODEL: str = "embedding-3"
LLM_MODEL: str = "glm-4v-flash"          # 视觉模型（用于 OCR 图片识别）
LLM_TEXT_MODEL: str = "glm-4-flash"      # 纯文本模型（用于成分提取、报告生成）

# ==================== 数据库路径 ====================
CHROMA_DB_PATH: str = "./data/chroma_db"
SQLITE_DB_PATH: str = "./data/petguard.db"
BLACKLIST_DATA_PATH: str = "./data/blacklist.json"

# ==================== 日志配置 ====================
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
LOG_FILE: str = os.getenv("LOG_FILE", "./data/petguard.log")

# ==================== 爬虫配置 ====================
FDA_RECALL_URL: str = (
    "https://www.fda.gov/animal-veterinary/"
    "safety-health/recalls-withdrawals"
)
CRAWLER_TIMEOUT: int = 30  # 请求超时时间（秒）
CRAWLER_RETRY_COUNT: int = 3  # 重试次数
CRAWLER_RETRY_DELAY: float = 2.0  # 重试间隔（秒）

# ==================== LLM 结构化配置 ====================
STRUCTURE_MAX_RETRIES: int = 3  # LLM 调用最大重试次数
STRUCTURE_TIMEOUT: int = 60  # LLM 请求超时时间（秒）

# ==================== Clerk 认证配置 ====================
CLERK_PUBLISHABLE_KEY: str = os.getenv("CLERK_PUBLISHABLE_KEY", "")
CLERK_SECRET_KEY: str = os.getenv("CLERK_SECRET_KEY", "")

# ==================== 频率限制配置 ====================
RATE_LIMIT_DAILY: int = int(os.getenv("RATE_LIMIT_DAILY", "3"))
