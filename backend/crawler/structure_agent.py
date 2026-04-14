"""
PetGuard AI - LLM 结构化代理模块

使用智谱 GLM-4-Flash 大模型将原始文本（如 FDA 召回公告）
提取为结构化的黑名单条目。
"""

import json
import time
from typing import Any

import httpx

from config import (
    LLM_MODEL,
    STRUCTURE_MAX_RETRIES,
    STRUCTURE_TIMEOUT,
    ZHIPU_API_KEY,
    ZHIPU_API_URL,
)
from utils.logger import default_logger

# 结构化提取的系统提示词
_SYSTEM_PROMPT: str = """\
你是一个专业的宠物食品安全数据提取助手。你的任务是从原始文本中提取宠物食品召回/违规信息，
并将其转换为结构化的 JSON 格式。

请严格按照以下 JSON Schema 提取信息，每条记录包含以下字段：
- brand: 品牌名称（字符串）
- product_line: 产品线名称（字符串）
- violation_ingredient: 违规/问题成分（字符串）
- risk_level: 风险等级，只能是 "high"、"medium" 或 "low"（字符串）
- detection_date: 检出日期，格式为 YYYY-MM-DD（字符串）
- source_url: 来源 URL（字符串，如无法提取则填空字符串）
- description: 违规详情描述（字符串）

请以 JSON 数组格式返回结果，不要包含任何其他文字说明。
如果文本中没有可提取的信息，返回空数组 []。
"""


class StructureAgent:
    """
    LLM 驱动的文本结构化代理。

    调用智谱 GLM-4-Flash 模型，将非结构化的宠物食品召回文本
    解析为标准化的黑名单条目列表。

    Attributes:
        api_key: 智谱 API 密钥。
        api_url: 智谱 API 基础 URL。
        model: 使用的 LLM 模型名称。
        max_retries: 最大重试次数。
        timeout: 请求超时时间（秒）。
    """

    def __init__(
        self,
        api_key: str | None = None,
        api_url: str | None = None,
        model: str | None = None,
        max_retries: int | None = None,
        timeout: int | None = None,
    ) -> None:
        """
        初始化 StructureAgent。

        Args:
            api_key: 智谱 API 密钥，默认从配置读取。
            api_url: 智谱 API URL，默认从配置读取。
            model: LLM 模型名称，默认从配置读取。
            max_retries: 最大重试次数，默认从配置读取。
            timeout: 请求超时时间（秒），默认从配置读取。
        """
        self.api_key: str = api_key or ZHIPU_API_KEY
        self.api_url: str = api_url or ZHIPU_API_URL
        self.model: str = model or LLM_MODEL
        self.max_retries: int = max_retries or STRUCTURE_MAX_RETRIES
        self.timeout: int = timeout or STRUCTURE_TIMEOUT

        default_logger.info(
            "StructureAgent 初始化完成 | model=%s | max_retries=%d",
            self.model,
            self.max_retries,
        )

    def _build_request_body(
        self,
        raw_text: str,
    ) -> dict[str, Any]:
        """
        构建发送给 LLM 的请求体。

        Args:
            raw_text: 待结构化的原始文本。

        Returns:
            dict: 符合 OpenAI 兼容格式的请求体。
        """
        return {
            "model": self.model,
            "messages": [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": raw_text},
            ],
            "temperature": 0.1,  # 低温度以保证输出稳定性
            "max_tokens": 4096,
        }

    def _parse_response(self, response_text: str) -> list[dict[str, Any]]:
        """
        解析 LLM 返回的文本，提取 JSON 数组。

        Args:
            response_text: LLM 返回的原始文本。

        Returns:
            list[dict]: 结构化的黑名单条目列表。

        Raises:
            json.JSONDecodeError: 当 LLM 返回的内容无法解析为 JSON 时。
        """
        # 尝试直接解析
        try:
            data = json.loads(response_text)
            if isinstance(data, list):
                return data
            # 如果返回的是单个对象，包装为列表
            if isinstance(data, dict):
                return [data]
        except json.JSONDecodeError:
            pass

        # 尝试从 markdown 代码块中提取 JSON
        if "```json" in response_text:
            start = response_text.index("```json") + 7
            end = response_text.index("```", start)
            data = json.loads(response_text[start:end].strip())
            if isinstance(data, list):
                return data
            return [data]

        if "```" in response_text:
            start = response_text.index("```") + 3
            end = response_text.index("```", start)
            data = json.loads(response_text[start:end].strip())
            if isinstance(data, list):
                return data
            return [data]

        raise json.JSONDecodeError(
            "无法从 LLM 响应中解析 JSON",
            response_text,
            0,
        )

    def structure(
        self,
        raw_text: str,
    ) -> list[dict[str, Any]]:
        """
        将原始文本结构化为黑名单条目列表。

        调用智谱 GLM-4-Flash 模型进行信息提取，
        内置重试机制以应对网络波动或 API 限流。

        Args:
            raw_text: 待结构化的原始文本内容。

        Returns:
            list[dict]: 结构化的黑名单条目列表。
                每个条目包含 brand, product_line, violation_ingredient,
                risk_level, detection_date, source_url, description 字段。

        Raises:
            RuntimeError: 当所有重试均失败时抛出。

        Example:
            >>> agent = StructureAgent()
            >>> results = agent.structure("FDA recalls brand X due to melamine...")
            >>> for item in results:
            ...     print(item["brand"], item["risk_level"])
        """
        url = f"{self.api_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        body = self._build_request_body(raw_text)

        last_error: Exception | None = None

        for attempt in range(1, self.max_retries + 1):
            try:
                default_logger.debug(
                    "StructureAgent 第 %d/%d 次调用 LLM...",
                    attempt,
                    self.max_retries,
                )

                with httpx.Client(timeout=self.timeout) as client:
                    response = client.post(url, headers=headers, json=body)
                    response.raise_for_status()

                result = response.json()
                content = result["choices"][0]["message"]["content"]

                structured_data = self._parse_response(content)

                default_logger.info(
                    "StructureAgent 成功提取 %d 条结构化记录",
                    len(structured_data),
                )
                return structured_data

            except httpx.HTTPStatusError as e:
                last_error = e
                default_logger.warning(
                    "StructureAgent HTTP 错误 (尝试 %d/%d): %s",
                    attempt,
                    self.max_retries,
                    str(e),
                )

            except httpx.RequestError as e:
                last_error = e
                default_logger.warning(
                    "StructureAgent 网络错误 (尝试 %d/%d): %s",
                    attempt,
                    self.max_retries,
                    str(e),
                )

            except (json.JSONDecodeError, KeyError, IndexError) as e:
                last_error = e
                default_logger.warning(
                    "StructureAgent 解析错误 (尝试 %d/%d): %s",
                    attempt,
                    self.max_retries,
                    str(e),
                )

            # 重试前等待，使用指数退避策略
            if attempt < self.max_retries:
                wait_time = 2 ** attempt
                default_logger.debug("等待 %d 秒后重试...", wait_time)
                time.sleep(wait_time)

        # 所有重试均失败
        error_msg = (
            f"StructureAgent 在 {self.max_retries} 次尝试后仍然失败: "
            f"{last_error}"
        )
        default_logger.error(error_msg)
        raise RuntimeError(error_msg) from last_error
