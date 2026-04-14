"""
PetGuard AI - FDA 宠物食品召回爬虫模块

从 FDA 官网抓取宠物食品召回信息，并通过 StructureAgent
将原始文本解析为结构化数据。若网页不可访问，则回退到本地
blacklist.json 数据源。
"""

import json
import os
import re
import time
from typing import Any

import httpx

from config import (
    CRAWLER_RETRY_COUNT,
    CRAWLER_RETRY_DELAY,
    CRAWLER_TIMEOUT,
    FDA_RECALL_URL,
)
from crawler.structure_agent import StructureAgent
from utils.logger import default_logger

# 本地黑名单文件的默认路径
_DEFAULT_BLACKLIST_PATH: str = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "data",
    "blacklist.json",
)


class FDACrawler:
    """
    FDA 宠物食品召回信息爬虫。

    从 FDA 官网抓取召回公告，使用 StructureAgent 进行结构化解析。
    当网页不可访问时，自动回退到本地 blacklist.json 文件。

    Attributes:
        recall_url: FDA 召回页面 URL。
        timeout: HTTP 请求超时时间（秒）。
        retry_count: 请求重试次数。
        retry_delay: 重试间隔（秒）。
        structure_agent: LLM 结构化代理实例。
    """

    def __init__(
        self,
        recall_url: str | None = None,
        timeout: int | None = None,
        retry_count: int | None = None,
        retry_delay: float | None = None,
        structure_agent: StructureAgent | None = None,
    ) -> None:
        """
        初始化 FDACrawler。

        Args:
            recall_url: FDA 召回页面 URL，默认从配置读取。
            timeout: HTTP 请求超时时间（秒），默认从配置读取。
            retry_count: 请求重试次数，默认从配置读取。
            retry_delay: 重试间隔（秒），默认从配置读取。
            structure_agent: StructureAgent 实例，默认自动创建。
        """
        self.recall_url: str = recall_url or FDA_RECALL_URL
        self.timeout: int = timeout or CRAWLER_TIMEOUT
        self.retry_count: int = retry_count or CRAWLER_RETRY_COUNT
        self.retry_delay: float = retry_delay or CRAWLER_RETRY_DELAY
        self.structure_agent: StructureAgent = (
            structure_agent or StructureAgent()
        )

        default_logger.info(
            "FDACrawler 初始化完成 | url=%s | timeout=%ds",
            self.recall_url,
            self.timeout,
        )

    def _fetch_page(self) -> str:
        """
        抓取 FDA 召回页面的 HTML 内容。

        内置重试机制，当请求失败时自动重试。

        Returns:
            str: 页面 HTML 文本内容。

        Raises:
            RuntimeError: 当所有重试均失败时抛出。
        """
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        }

        last_error: Exception | None = None

        for attempt in range(1, self.retry_count + 1):
            try:
                default_logger.debug(
                    "FDACrawler 第 %d/%d 次抓取: %s",
                    attempt,
                    self.retry_count,
                    self.recall_url,
                )

                with httpx.Client(
                    timeout=self.timeout,
                    follow_redirects=True,
                ) as client:
                    response = client.get(self.recall_url, headers=headers)
                    response.raise_for_status()

                default_logger.info(
                    "FDACrawler 成功抓取页面 | 状态码=%d | 内容长度=%d",
                    response.status_code,
                    len(response.text),
                )
                return response.text

            except httpx.HTTPStatusError as e:
                last_error = e
                default_logger.warning(
                    "FDACrawler HTTP 错误 (尝试 %d/%d): %s",
                    attempt,
                    self.retry_count,
                    str(e),
                )

            except httpx.RequestError as e:
                last_error = e
                default_logger.warning(
                    "FDACrawler 网络错误 (尝试 %d/%d): %s",
                    attempt,
                    self.retry_count,
                    str(e),
                )

            # 重试前等待
            if attempt < self.retry_count:
                time.sleep(self.retry_delay)

        error_msg = (
            f"FDACrawler 在 {self.retry_count} 次尝试后仍然无法访问页面: "
            f"{last_error}"
        )
        default_logger.error(error_msg)
        raise RuntimeError(error_msg) from last_error

    def _extract_recall_text(self, html: str) -> str:
        """
        从 HTML 中提取召回相关的文本内容。

        使用简单的正则表达式去除 HTML 标签和多余空白，
        提取有意义的文本段落供 LLM 解析。

        Args:
            html: 原始 HTML 内容。

        Returns:
            str: 清洗后的文本内容。
        """
        # 移除 script 和 style 标签及其内容
        text = re.sub(r"<script[^>]*>.*?</script>", "", html, flags=re.DOTALL | re.IGNORECASE)
        text = re.sub(r"<style[^>]*>.*?</style>", "", text, flags=re.DOTALL | re.IGNORECASE)

        # 移除所有 HTML 标签
        text = re.sub(r"<[^>]+>", " ", text)

        # 合并多余空白
        text = re.sub(r"\s+", " ", text).strip()

        # 截取前 8000 字符，避免超出 LLM 上下文限制
        if len(text) > 8000:
            text = text[:8000]
            default_logger.debug("文本已截断至 8000 字符")

        return text

    def _load_local_blacklist(
        self,
        filepath: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        从本地 JSON 文件加载黑名单数据。

        当 FDA 页面不可访问时，使用此方法作为回退数据源。

        Args:
            filepath: 黑名单 JSON 文件路径，默认使用内置路径。

        Returns:
            list[dict]: 黑名单条目列表。

        Raises:
            FileNotFoundError: 当本地文件不存在时抛出。
            json.JSONDecodeError: 当文件内容不是有效 JSON 时抛出。
        """
        path = filepath or _DEFAULT_BLACKLIST_PATH

        default_logger.info("FDACrawler 回退到本地数据源: %s", path)

        if not os.path.exists(path):
            raise FileNotFoundError(f"本地黑名单文件不存在: {path}")

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        default_logger.info(
            "FDACrawler 从本地加载了 %d 条黑名单记录",
            len(data),
        )
        return data

    def crawl(
        self,
        use_local_fallback: bool = True,
    ) -> list[dict[str, Any]]:
        """
        执行爬取任务，返回结构化的召回数据。

        优先尝试从 FDA 官网抓取并解析数据；
        若失败且 use_local_fallback 为 True，则回退到本地 blacklist.json。

        Args:
            use_local_fallback: 是否在爬取失败时使用本地数据，默认为 True。

        Returns:
            list[dict]: 结构化的黑名单/召回条目列表。

        Example:
            >>> crawler = FDACrawler()
            >>> results = crawler.crawl()
            >>> print(f"获取到 {len(results)} 条召回记录")
        """
        try:
            # 第一步：抓取 FDA 页面
            html = self._fetch_page()

            # 第二步：提取文本
            text = self._extract_recall_text(html)

            if not text or len(text) < 50:
                default_logger.warning(
                    "提取的文本内容过短（%d 字符），可能页面结构已变化",
                    len(text),
                )
                if use_local_fallback:
                    return self._load_local_blacklist()
                return []

            # 第三步：使用 LLM 结构化
            structured_data = self.structure_agent.structure(text)
            return structured_data

        except Exception as e:
            default_logger.error(
                "FDACrawler 爬取失败: %s | 使用本地回退=%s",
                str(e),
                use_local_fallback,
            )
            if use_local_fallback:
                return self._load_local_blacklist()
            raise
