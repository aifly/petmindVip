"""
PetGuard AI - 相似度检索模块

基于 ChromaDB 的向量相似度检索器，支持按成分名称查询安全风险证据，
并可按品牌进行过滤。
"""

from typing import Any

import chromadb
from openai import OpenAI

from config import EMBEDDING_MODEL, ZHIPU_API_KEY, ZHIPU_API_URL
from utils.logger import default_logger


class Retriever:
    """基于 ChromaDB 的相似度检索器"""

    def __init__(self, persist_directory: str) -> None:
        """
        初始化检索器，连接已有的 ChromaDB 集合。

        Args:
            persist_directory: ChromaDB 持久化存储目录路径。
        """
        self.persist_directory: str = persist_directory
        self.logger = default_logger

        # 连接 ChromaDB 客户端
        self.chroma_client: chromadb.ClientAPI = chromadb.PersistentClient(
            path=persist_directory
        )

        # 获取已有集合
        self.collection: chromadb.Collection = self.chroma_client.get_or_create_collection(
            name="pet_food_safety",
            metadata={"hnsw:space": "cosine"},
        )

        # 初始化智谱 Embedding 客户端（用于查询向量生成）
        self.embedding_client: OpenAI = OpenAI(
            api_key=ZHIPU_API_KEY,
            base_url=f"{ZHIPU_API_URL}/",
        )

        self.logger.info(
            f"检索器初始化完成，存储目录: {persist_directory}，"
            f"集合文档数: {self.collection.count()}"
        )

    def _get_query_embedding(self, query: str) -> list[float]:
        """
        获取查询文本的嵌入向量。

        Args:
            query: 查询文本。

        Returns:
            list[float]: 查询向量。

        Raises:
            Exception: 当 API 调用失败时抛出。
        """
        try:
            response = self.embedding_client.embeddings.create(
                model=EMBEDDING_MODEL,
                input=[query],
            )
            embedding: list[float] = response.data[0].embedding
            self.logger.debug(f"查询向量维度: {len(embedding)}")
            return embedding
        except Exception as e:
            self.logger.error(f"获取查询嵌入向量失败: {e}")
            raise

    def search(
        self,
        query: str,
        brand: str = "",
        top_k: int = 3,
    ) -> list[dict[str, Any]]:
        """
        搜索与查询相关的安全风险证据。

        Args:
            query: 待搜索的成分名称或安全关注点。
            brand: 可选的品牌过滤条件，为空时不做品牌过滤。
            top_k: 返回结果数量，默认为 3。

        Returns:
            list[dict]: 检索结果列表，每项包含:
                - text: 文档文本内容
                - metadata: 元数据（brand, risk_level, violation_ingredient）
                - distance: 与查询的余弦距离（越小越相似）

        Raises:
            ValueError: 当 ChromaDB 集合为空时抛出。
            Exception: 当检索过程中出现错误时抛出。
        """
        self.logger.info(f"正在检索，查询: '{query}'，品牌过滤: '{brand}'，top_k: {top_k}")

        try:
            # 检查集合是否有数据
            if self.collection.count() == 0:
                self.logger.warning("ChromaDB 集合为空，无法检索")
                return []

            # 获取查询向量
            query_embedding: list[float] = self._get_query_embedding(query)

            # 构建查询参数
            query_params: dict[str, Any] = {
                "query_embeddings": [query_embedding],
                "n_results": top_k,
            }

            # 如果指定了品牌，添加过滤条件
            if brand:
                query_params["where"] = {"brand": brand}
                self.logger.debug(f"添加品牌过滤条件: {brand}")

            # 执行查询
            results: dict[str, Any] = self.collection.query(**query_params)

            # 解析结果
            search_results: list[dict[str, Any]] = []

            if results and results["documents"] and results["documents"][0]:
                documents: list[str] = results["documents"][0]
                metadatas: list[dict[str, str]] = results["metadatas"][0]
                distances: list[float] = results["distances"][0]

                for doc, meta, dist in zip(documents, metadatas, distances):
                    search_results.append({
                        "text": doc,
                        "metadata": meta,
                        "distance": dist,
                    })

            self.logger.info(f"检索完成，返回 {len(search_results)} 条结果")
            return search_results

        except Exception as e:
            self.logger.error(f"检索失败: {e}")
            raise
