"""
PetGuard AI - 知识库管理模块

将黑名单数据转化为文档块，通过智谱 Embedding API 生成向量，
并存储到 ChromaDB 中，为后续 RAG 检索提供知识基础。
"""

import json
import uuid
from typing import Any

import chromadb
from openai import OpenAI

from config import EMBEDDING_MODEL, ZHIPU_API_KEY, ZHIPU_API_URL
from utils.logger import default_logger


class KnowledgeManager:
    """将黑名单数据转化为文档块并存储到 ChromaDB"""

    def __init__(self, persist_directory: str) -> None:
        """
        初始化知识库管理器。

        Args:
            persist_directory: ChromaDB 持久化存储目录路径。
        """
        self.persist_directory: str = persist_directory
        self.logger = default_logger

        # 初始化 ChromaDB 客户端（持久化模式）
        self.chroma_client: chromadb.ClientAPI = chromadb.PersistentClient(
            path=persist_directory
        )

        # 获取或创建集合，使用余弦相似度
        self.collection: chromadb.Collection = self.chroma_client.get_or_create_collection(
            name="pet_food_safety",
            metadata={"hnsw:space": "cosine"},
        )

        # 初始化智谱 Embedding 客户端（OpenAI 兼容接口）
        self.embedding_client: OpenAI = OpenAI(
            api_key=ZHIPU_API_KEY,
            base_url=f"{ZHIPU_API_URL}/",
            timeout=120.0,  # 嵌入向量 API 超时 120 秒
        )

        self.logger.info(
            f"知识库管理器初始化完成，存储目录: {persist_directory}，"
            f"集合文档数: {self.collection.count()}"
        )

    def load_blacklist_data(self, json_path: str) -> list[dict[str, Any]]:
        """
        从 JSON 文件加载黑名单数据。

        Args:
            json_path: 黑名单 JSON 文件路径。

        Returns:
            list[dict]: 黑名单记录列表。

        Raises:
            FileNotFoundError: 当 JSON 文件不存在时抛出。
            json.JSONDecodeError: 当 JSON 格式错误时抛出。
        """
        self.logger.info(f"正在加载黑名单数据: {json_path}")
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                records: list[dict[str, Any]] = json.load(f)
            self.logger.info(f"成功加载 {len(records)} 条黑名单记录")
            return records
        except FileNotFoundError:
            self.logger.error(f"黑名单文件不存在: {json_path}")
            raise
        except json.JSONDecodeError as e:
            self.logger.error(f"黑名单 JSON 格式错误: {e}")
            raise

    def create_document_chunks(self, records: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """
        将每条黑名单记录转化为文本文档块，用于嵌入向量生成。

        每个文档块格式化为结构化文本，包含品牌、产品线、违规成分、
        风险等级、检测日期、描述、影响物种和来源信息。

        Args:
            records: 黑名单记录列表。

        Returns:
            list[dict]: 文档块列表，每个块包含:
                - id: 唯一标识符
                - text: 格式化的文本内容
                - metadata: 元数据（品牌、风险等级、违规成分）
        """
        self.logger.info(f"正在创建文档块，共 {len(records)} 条记录")
        chunks: list[dict[str, Any]] = []

        for record in records:
            # 生成唯一文档 ID
            doc_id: str = str(uuid.uuid4())

            # 格式化文档文本
            text: str = (
                f"品牌: {record.get('brand', '未知')}\n"
                f"产品线: {record.get('product_line', '未知')}\n"
                f"违规成分: {record.get('violation_ingredient', '未知')}\n"
                f"风险等级: {record.get('risk_level', '未知')}\n"
                f"检测日期: {record.get('detection_date', '未知')}\n"
                f"描述: {record.get('description', '无描述')}\n"
                f"影响物种: {record.get('affected_species', '未知')}\n"
                f"来源: {record.get('source_url', '无来源')}"
            )

            # 构建元数据
            metadata: dict[str, str] = {
                "brand": record.get("brand", "未知"),
                "risk_level": record.get("risk_level", "未知"),
                "violation_ingredient": record.get("violation_ingredient", "未知"),
            }

            chunks.append({
                "id": doc_id,
                "text": text,
                "metadata": metadata,
            })

        self.logger.info(f"成功创建 {len(chunks)} 个文档块")
        return chunks

    def _get_embeddings(self, texts: list[str]) -> list[list[float]]:
        """
        调用智谱 Embedding API 获取文本向量（分批处理）。

        Args:
            texts: 待嵌入的文本列表。

        Returns:
            list[list[float]]: 对应的向量列表。

        Raises:
            Exception: 当 API 调用失败时抛出。
        """
        self.logger.info(f"正在获取 {len(texts)} 条文本的嵌入向量")
        all_embeddings: list[list[float]] = []
        batch_size: int = 10  # 每批最多 10 条

        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            self.logger.info(f"正在处理第 {i // batch_size + 1} 批，共 {len(batch)} 条文本")
            try:
                response = self.embedding_client.embeddings.create(
                    model=EMBEDDING_MODEL,
                    input=batch,
                )
                batch_embeddings = [item.embedding for item in response.data]
                all_embeddings.extend(batch_embeddings)
                self.logger.info(f"第 {i // batch_size + 1} 批嵌入向量获取成功")
            except Exception as e:
                self.logger.error(f"第 {i // batch_size + 1} 批嵌入向量获取失败: {e}")
                raise

        self.logger.info(f"全部 {len(texts)} 条嵌入向量获取成功")
        return all_embeddings

    def build_knowledge_base(self, json_path: str) -> int:
        """
        完整的知识库构建流水线：加载数据 -> 创建文档块 -> 生成嵌入 -> 存储到 ChromaDB。

        Args:
            json_path: 黑名单 JSON 文件路径。

        Returns:
            int: 成功存储的文档数量。

        Raises:
            Exception: 当构建过程中出现错误时抛出。
        """
        self.logger.info("开始构建知识库...")

        try:
            # 第一步：加载黑名单数据
            records: list[dict[str, Any]] = self.load_blacklist_data(json_path)
            if not records:
                self.logger.warning("黑名单数据为空，跳过知识库构建")
                return 0

            # 第二步：创建文档块
            chunks: list[dict[str, Any]] = self.create_document_chunks(records)

            # 第三步：批量获取嵌入向量
            texts: list[str] = [chunk["text"] for chunk in chunks]
            embeddings: list[list[float]] = self._get_embeddings(texts)

            # 第四步：清理旧数据并存储到 ChromaDB
            if self.collection.count() > 0:
                self.logger.info(
                    f"检测到已有 {self.collection.count()} 条旧数据，正在清理..."
                )
                # 按集合名称删除后重建，确保数据干净
                self.chroma_client.delete_collection("pet_food_safety")
                self.collection = self.chroma_client.get_or_create_collection(
                    name="pet_food_safety",
                    metadata={"hnsw:space": "cosine"},
                )
                self.logger.info("旧数据清理完成，集合已重建")

            ids: list[str] = [chunk["id"] for chunk in chunks]
            metadatas: list[dict[str, str]] = [chunk["metadata"] for chunk in chunks]

            self.collection.add(
                ids=ids,
                embeddings=embeddings,
                documents=texts,
                metadatas=metadatas,
            )

            stored_count: int = self.collection.count()
            self.logger.info(
                f"知识库构建完成！当前集合中共有 {stored_count} 条文档"
            )
            return len(chunks)

        except Exception as e:
            self.logger.error(f"知识库构建失败: {e}")
            raise
