"""
PetGuard AI - RAG 检索增强生成模块

提供知识库管理和相似度检索功能，用于宠物食品安全风险分析。
"""

from rag.knowledge_manager import KnowledgeManager
from rag.retriever import Retriever

__all__ = ["KnowledgeManager", "Retriever"]
