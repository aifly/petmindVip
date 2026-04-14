"""
PetGuard AI - 核心审计服务模块

提供完整的宠物食品安全审计流水线：
图片 OCR -> 成分提取 -> RAG 检索 -> AI 分析报告生成。
"""

import json
import logging
import re
from typing import Any

import httpx

import config
from rag.retriever import Retriever

logger = logging.getLogger("petguard")


def _robust_json_parse(content: str) -> Any:
    """
    健壮的 JSON 解析：依次尝试多种策略提取 JSON。

    策略顺序：
    1. 直接解析（最理想情况）
    2. 从 markdown 代码块中提取
    3. 用正则匹配第一个 JSON 数组或对象
    """
    text = content.strip()

    # 策略 1：直接解析
    try:
        return json.loads(text)
    except (json.JSONDecodeError, ValueError):
        pass

    # 策略 2：从 markdown 代码块中提取
    code_block_match = re.search(r'```(?:json)?\s*([\s\S]*?)```', text)
    if code_block_match:
        try:
            return json.loads(code_block_match.group(1).strip())
        except (json.JSONDecodeError, ValueError):
            pass

    # 策略 3：正则匹配第一个 JSON 数组 [...] 或对象 {...}
    # 先尝试数组
    array_match = re.search(r'\[.*\]', text, re.DOTALL)
    if array_match:
        try:
            return json.loads(array_match.group(0))
        except (json.JSONDecodeError, ValueError):
            pass

    # 再尝试对象
    object_match = re.search(r'\{.*\}', text, re.DOTALL)
    if object_match:
        try:
            return json.loads(object_match.group(0))
        except (json.JSONDecodeError, ValueError):
            pass

    raise ValueError(f"无法从 LLM 响应中提取有效 JSON，原始内容: {text[:500]}")


class AuditService:
    """核心审计服务：图片OCR -> 成分提取 -> RAG检索 -> AI分析"""

    def __init__(self, retriever: Retriever) -> None:
        """
        初始化审计服务。

        Args:
            retriever: RAG 检索器实例，用于查询成分安全知识库。
        """
        self.retriever = retriever
        self.api_key: str = config.ZHIPU_API_KEY
        self.api_url: str = config.ZHIPU_API_URL
        self.model: str = config.LLM_MODEL           # 视觉模型（OCR）
        self.text_model: str = config.LLM_TEXT_MODEL  # 纯文本模型（提取/报告）
        logger.info("审计服务初始化完成")

    async def analyze_image(self, image_base64: str) -> dict[str, Any]:
        """
        完整审计流水线：对宠物食品成分标签图片进行安全审计。

        处理步骤：
        1. 使用 GLM-4V-Flash 对成分标签图片进行 OCR 识别
        2. 从 OCR 文本中提取干净的成分列表
        3. 对每个成分在知识库中进行 RAG 检索
        4. 将成分和检索证据构建为提示词
        5. 调用 LLM 生成最终审计报告

        Args:
            image_base64: Base64 编码的成分标签图片字符串。

        Returns:
            dict: 审计报告，包含风险评分、问题成分、安全成分、建议等。

        Raises:
            ValueError: 当图片为空时抛出。
            Exception: 当审计过程中出现错误时抛出。
        """
        if not image_base64:
            raise ValueError("图片数据不能为空")

        logger.info("开始执行审计流水线...")

        try:
            # 第一步：OCR 识别成分标签
            logger.info("第一步：OCR 识别成分标签图片")
            ocr_text: str = await self._ocr_image(image_base64)
            logger.info(f"OCR 识别完成，提取文本长度: {len(ocr_text)}")

            # 第二步：提取成分列表
            logger.info("第二步：从 OCR 文本中提取成分列表")
            ingredients: list[str] = await self._extract_ingredients(ocr_text)
            logger.info(f"成分提取完成，共识别 {len(ingredients)} 个成分: {ingredients}")

            if not ingredients:
                logger.warning("未从图片中提取到任何成分")
                return {
                    "risk_score": 0,
                    "risk_level": "安全",
                    "problematic_ingredients": [],
                    "safe_ingredients": [],
                    "evidence": [],
                    "recommendations": ["未能从图片中识别到成分信息，请确认图片清晰度后重试。"],
                    "summary": "无法完成审计：图片中未检测到有效的成分列表。",
                }

            # 第三步：RAG 检索安全证据
            logger.info("第三步：对每个成分进行 RAG 检索")
            evidence: list[dict[str, Any]] = await self._search_evidence(ingredients)
            logger.info(f"RAG 检索完成，共收集 {len(evidence)} 条证据")

            # 第四步：生成审计报告
            logger.info("第四步：生成最终审计报告")
            report: dict[str, Any] = await self._generate_report(ingredients, evidence)
            logger.info(
                f"审计报告生成完成，风险评分: {report.get('risk_score')}，"
                f"风险等级: {report.get('risk_level')}"
            )

            return report

        except Exception as e:
            logger.error(f"审计流水线执行失败: {e}")
            raise

    async def _ocr_image(self, image_base64: str) -> str:
        """
        使用 GLM-4V-Flash 对成分标签图片进行 OCR 文字识别。

        将 Base64 编码的图片连同识别提示词发送至智谱 API，
        利用视觉语言模型提取图片中的文字内容。

        Args:
            image_base64: Base64 编码的图片字符串。

        Returns:
            str: OCR 识别出的文本内容。

        Raises:
            Exception: 当 API 调用失败时抛出。
        """
        logger.info("正在调用 GLM-4V-Flash 进行 OCR 识别...")

        url: str = f"{self.api_url}/chat/completions"
        headers: dict[str, str] = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload: dict[str, Any] = {
            "model": "glm-4v-flash",
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{image_base64}"
                            },
                        },
                        {
                            "type": "text",
                            "text": (
                                "请仔细识别这张宠物食品包装上的成分标签，"
                                "完整提取出所有成分信息。"
                                "请保持原文，不要遗漏任何成分。"
                            ),
                        },
                    ],
                }
            ],
            "max_tokens": 1024,
        }

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                result: dict[str, Any] = response.json()

            ocr_text: str = (
                result.get("choices", [{}])[0]
                .get("message", {})
                .get("content", "")
            )

            if not ocr_text:
                logger.warning("OCR 识别结果为空")
                raise ValueError("OCR 未能识别出任何文字内容")

            logger.info(f"OCR 识别成功，文本长度: {len(ocr_text)}")
            return ocr_text

        except httpx.HTTPStatusError as e:
            logger.error(f"OCR API 请求失败，状态码: {e.response.status_code}，响应: {e.response.text}")
            raise Exception(f"OCR API 请求失败: {e.response.status_code}") from e
        except httpx.RequestError as e:
            logger.error(f"OCR API 网络请求异常: {e}")
            raise Exception(f"OCR 网络请求异常: {e}") from e

    async def _extract_ingredients(self, ocr_text: str) -> list[str]:
        """
        使用 LLM 从 OCR 文本中提取干净的成分名称列表。

        将 OCR 识别的原始文本发送给 LLM，要求其从中提取出
        各个成分的名称，并以 JSON 数组格式返回。

        Args:
            ocr_text: OCR 识别出的原始文本。

        Returns:
            list[str]: 成分名称列表。

        Raises:
            Exception: 当 API 调用或 JSON 解析失败时抛出。
        """
        logger.info("正在使用 LLM 提取成分列表...")

        url: str = f"{self.api_url}/chat/completions"
        headers: dict[str, str] = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        system_prompt: str = (
            "你是一位专业的宠物食品成分分析专家。"
            "请从以下 OCR 识别文本中提取出所有宠物食品成分的名称。\n"
            "要求：\n"
            "1. 只返回成分名称，不要包含含量百分比、括号说明等额外信息\n"
            "2. 去除重复成分\n"
            "3. 以 JSON 数组格式返回，例如：[\"成分1\", \"成分2\", \"成分3\"]\n"
            "4. 只返回 JSON 数组，不要包含其他文字说明"
        )

        payload: dict[str, Any] = {
            "model": self.text_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": ocr_text},
            ],
            "max_tokens": 1024,
            "temperature": 0.1,
        }

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                result: dict[str, Any] = response.json()

            content: str = (
                result.get("choices", [{}])[0]
                .get("message", {})
                .get("content", "")
            )

            # 使用健壮的 JSON 解析
            ingredients: list[str] = _robust_json_parse(content)
            logger.info(f"成功提取 {len(ingredients)} 个成分: {ingredients}")
            return ingredients

        except ValueError as e:
            logger.error(f"成分列表 JSON 解析失败，原始内容: {content}，错误: {e}")
            raise Exception(f"成分提取结果解析失败: {e}") from e
        except httpx.HTTPStatusError as e:
            logger.error(f"成分提取 API 请求失败，状态码: {e.response.status_code}")
            raise Exception(f"成分提取 API 请求失败: {e.response.status_code}") from e
        except httpx.RequestError as e:
            logger.error(f"成分提取 API 网络请求异常: {e}")
            raise Exception(f"成分提取网络请求异常: {e}") from e

    async def _search_evidence(self, ingredients: list[str]) -> list[dict[str, Any]]:
        """
        对每个成分在 RAG 知识库中检索安全风险证据。

        逐个查询成分名称，收集相关的安全风险文档。
        通过相似度阈值过滤无关证据，避免干扰 LLM 判断。

        Args:
            ingredients: 成分名称列表。

        Returns:
            list[dict]: 证据列表，每项包含成分名称和对应的检索结果。
        """
        logger.info(f"正在对 {len(ingredients)} 个成分进行 RAG 检索...")
        all_evidence: list[dict[str, Any]] = []
        # ChromaDB 默认用 L2 距离，值越小越相似
        # > 1.5 基本不相关，过滤掉以减少噪音
        distance_threshold: float = 1.5

        for ingredient in ingredients:
            try:
                results: list[dict[str, Any]] = self.retriever.search(
                    query=ingredient,
                    top_k=3,
                )
                relevant_count: int = 0
                for result in results:
                    distance: float = result.get("distance", 999.0)
                    if distance < distance_threshold:
                        all_evidence.append({
                            "ingredient": ingredient,
                            "text": result.get("text", ""),
                            "metadata": result.get("metadata", {}),
                            "distance": distance,
                        })
                        relevant_count += 1
                logger.debug(
                    f"成分 '{ingredient}' 检索到 {len(results)} 条，"
                    f"其中 {relevant_count} 条相关（阈值<{distance_threshold}）"
                )
            except Exception as e:
                logger.warning(f"成分 '{ingredient}' 检索失败，跳过: {e}")
                continue

        # 限制总证据数量，防止 prompt 过长导致 LLM 被带偏
        max_evidence: int = 20
        if len(all_evidence) > max_evidence:
            # 按相似度排序，只保留最相关的
            all_evidence.sort(key=lambda x: x.get("distance", 999.0))
            all_evidence = all_evidence[:max_evidence]
            logger.info(f"证据数量超过 {max_evidence} 条，已按相似度截断")

        logger.info(f"RAG 检索完成，共收集 {len(all_evidence)} 条相关证据")
        return all_evidence

    async def _generate_report(
        self,
        ingredients: list[str],
        evidence: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """
        根据成分列表和检索证据生成最终审计报告。

        将成分和证据组织为结构化提示词，调用 LLM 生成包含
        风险评分、问题成分、安全成分、建议和总结的完整审计报告。

        Args:
            ingredients: 成分名称列表。
            evidence: RAG 检索到的证据列表。

        Returns:
            dict: 审计报告，结构包含 risk_score、risk_level、
                  problematic_ingredients、safe_ingredients、
                  evidence、recommendations、summary。

        Raises:
            Exception: 当 API 调用或 JSON 解析失败时抛出。
        """
        logger.info("正在生成审计报告...")

        # 已知风险关键词：只有证据中包含这些关键词时，才认为是成分本身的风险
        # 而非生产过程中的污染（如沙门氏菌召回）
        RISK_KEYWORDS: list[str] = [
            "BHA", "BHT", "Ethoxyquin", "ethoxyquin",
            "Propylene Glycol", "propylene glycol",
            "Menadione", "menadione", "vitamin K3",
            "Red 40", "Yellow 5", "Yellow 6", "Blue 2",
            "by-product", "byproduct", "meat and bone meal",
            "aflatoxin", "ochratoxin", "fumonisin", "mycotoxin",
            "melamine", "三聚氰胺",
            "corn syrup", "caramel color",
            "lead", "arsenic", "mercury", "cadmium",
            "pesticide", "农药",
        ]

        # 天然安全食材白名单：这些成分即使有召回记录，也是污染问题而非成分本身问题
        SAFE_INGREDIENTS: set[str] = {
            "chicken", "beef", "salmon", "turkey", "lamb", "duck", "pork", "fish",
            "deboned chicken", "chicken meal", "chicken liver", "chicken fat",
            "chicken by-product", "salmon oil", "salmon meal",
            "brown rice", "white rice", "rice", "oatmeal", "oats", "barley",
            "sweet potato", "potato", "peas", "chickpeas", "lentils",
            "carrots", "spinach", "broccoli", "kale", "blueberries",
            "cranberries", "apples", "pear", "pumpkin", "squash",
            "flaxseed", "canola oil", "coconut oil", "sunflower oil",
            "natural flavor", "salt", "potassium chloride", "choline chloride",
            "calcium carbonate", "zinc proteinate", "iron proteinate",
            "copper proteinate", "vitamin e supplement", "vitamin a supplement",
            "vitamin d supplement", "vitamin b12 supplement",
            "dried kelp", "dried beet pulp", "dried egg product",
            "yogurt", "cheese", "whey", "egg",
            "tapioca", "pea fiber", "tomato pomace",
        }

        # 过滤证据：只保留包含风险关键词的证据
        filtered_evidence: list[dict[str, Any]] = []
        for ev in evidence:
            text = ev.get("text", "").lower()
            ingredient = ev.get("ingredient", "").lower()
            # 如果成分在安全白名单中，跳过其证据
            is_safe = any(safe in ingredient for safe in SAFE_INGREDIENTS)
            if is_safe:
                continue
            # 只保留包含已知风险关键词的证据
            has_risk_keyword = any(kw.lower() in text for kw in RISK_KEYWORDS)
            if has_risk_keyword:
                filtered_evidence.append(ev)

        logger.info(
            f"证据过滤：原始 {len(evidence)} 条 -> 过滤后 {len(filtered_evidence)} 条"
        )

        # 构建证据文本
        evidence_text: str = ""
        if filtered_evidence:
            for i, ev in enumerate(filtered_evidence, 1):
                evidence_text += (
                    f"\n证据 {i}：\n"
                    f"  相关成分: {ev.get('ingredient', '未知')}\n"
                    f"  内容: {ev.get('text', '无内容')}\n"
                )
        else:
            evidence_text = "\n未在知识库中检索到直接相关的安全风险证据。"

        # 构建用户提示词
        user_prompt: str = (
            f"请对以下宠物食品成分进行安全审计：\n\n"
            f"成分列表：{json.dumps(ingredients, ensure_ascii=False)}\n\n"
            f"知识库检索证据（已过滤掉无关的污染召回记录）：{evidence_text}"
        )

        # 系统提示词
        system_prompt: str = (
            "你是一位专业的宠物食品安全审计专家。根据提供的成分列表和安全知识库证据，生成审计报告。\n"
            "\n"
            "【核心判断原则 - 极其重要，必须严格遵守】\n"
            "以下成分是天然安全食材，即使知识库中有召回记录，也必须标记为安全成分：\n"
            "- 所有肉类：Chicken、Beef、Salmon、Turkey、Lamb、Duck、Pork、Fish 及其衍生品\n"
            "- 所有蔬菜水果：Sweet Potatoes、Peas、Carrots、Spinach、Blueberries、Cranberries、Pumpkin 等\n"
            "- 所有谷物：Brown Rice、Oatmeal、Barley 等\n"
            "- 所有油脂：Canola Oil、Coconut Oil、Salmon Oil、Chicken Fat、Flaxseed 等\n"
            "- 所有维生素矿物质补充剂：Vitamin E Supplement、Zinc Proteinate、Choline Chloride 等\n"
            "- Natural Flavor、Salt、Dried Egg Product、Dried Beet Pulp、Dried Kelp 等\n"
            "\n"
            "只有以下类型的成分才应标记为问题成分：\n"
            "- 人工防腐剂：BHA、BHT、Ethoxyquin\n"
            "- 有毒添加剂：Propylene Glycol（猫有毒）、Menadione/维生素K3（肝毒性争议）\n"
            "- 人工色素：Red 40、Yellow 5、Blue 2 等\n"
            "- 低品质副产品：Meat and Bone Meal、By-Product Meal\n"
            "- 不必要添加糖：Corn Syrup、Sugar、Caramel Color\n"
            "- 真菌毒素：Aflatoxin、Ochratoxin、Fumonisin\n"
            "- 重金属/农药残留\n"
            "\n"
            "【输出要求】\n"
            "1. 只基于提供的证据进行分析，严禁编造数据\n"
            "2. 如果没有找到风险证据，所有成分都应标记为安全，risk_score 应为 0-20\n"
            "3. 风险评分范围 0-100（0=完全安全，100=极度危险）\n"
            "4. 必须以纯 JSON 格式返回，不要用 markdown 代码块包裹\n"
            "5. 所有输出内容必须使用中文（成分名保留英文原名）\n"
            "6. problematic_ingredients 只包含真正有风险的成分\n"
            "7. safe_ingredients 应包含所有天然、安全的食材成分\n"
            "8. reason 字段必须说明具体危害机制\n"
            "\n"
            "返回格式（纯 JSON，不要 ``` 包裹）：\n"
            "{\n"
            '  "risk_score": 85,\n'
            '  "risk_level": "危险",\n'
            '  "problematic_ingredients": [\n'
            '    {"name": "BHA", "reason": "BHA是一种人工合成抗氧化剂，被发现在动物实验中可能导致癌症", "evidence_source": "FDA 宠物食品召回记录"}\n'
            "  ],\n"
            '  "safe_ingredients": [\n'
            '    {"name": "Deboned Chicken", "note": "优质动物蛋白来源，安全性良好"}\n'
            "  ],\n"
            '  "evidence": [\n'
            '    {"source": "FDA", "detail": "2024年召回含BHA的宠物食品"}\n'
            "  ],\n"
            '  "recommendations": ["建议选择不含人工防腐剂的天然粮"],\n'
            '  "summary": "该产品含有多种已知高风险成分，建议更换。"\n'
            "}\n"
            "\n"
            "risk_level 映射规则：\n"
            "- risk_score >= 70: \"危险\"\n"
            "- risk_score >= 40: \"注意\"\n"
            "- risk_score < 40: \"安全\"\n"
        )

        url: str = f"{self.api_url}/chat/completions"
        headers: dict[str, str] = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload: dict[str, Any] = {
            "model": self.text_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "max_tokens": 4096,
            "temperature": 0.3,
        }

        try:
            async with httpx.AsyncClient(timeout=90.0) as client:
                response = await client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                result: dict[str, Any] = response.json()

            content: str = (
                result.get("choices", [{}])[0]
                .get("message", {})
                .get("content", "")
            )

            # 使用健壮的 JSON 解析
            report: dict[str, Any] = _robust_json_parse(content)

            # 校验必要字段
            required_fields: list[str] = [
                "risk_score", "risk_level", "problematic_ingredients",
                "safe_ingredients", "evidence", "recommendations", "summary",
            ]
            for field in required_fields:
                if field not in report:
                    logger.warning(f"审计报告缺少字段: {field}，使用默认值")
                    report[field] = [] if field != "summary" else "报告生成不完整"

            logger.info(
                f"审计报告生成成功，风险评分: {report.get('risk_score')}，"
                f"风险等级: {report.get('risk_level')}"
            )
            return report

        except ValueError as e:
            logger.error(f"审计报告 JSON 解析失败，原始内容: {content}，错误: {e}")
            raise Exception(f"审计报告解析失败: {e}") from e
        except httpx.HTTPStatusError as e:
            logger.error(f"审计报告生成 API 请求失败，状态码: {e.response.status_code}，响应: {e.response.text}")
            raise Exception(f"审计报告 API 请求失败: {e.response.status_code}") from e
        except httpx.RequestError as e:
            logger.error(f"审计报告生成 API 网络请求异常: {e}")
            raise Exception(f"审计报告生成网络请求异常: {e}") from e
