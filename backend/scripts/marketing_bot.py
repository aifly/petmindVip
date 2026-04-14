#!/usr/bin/env python3
"""
PetGuard AI - 营销内容生成机器人

从 RAG 数据库中随机抽取高风险品牌，生成 3 种风格的小红书营销文案。
"""

import json
import logging
import os
import random
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx

# ==================== 配置 ====================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("marketing_bot")

# 智谱 AI 配置
ZHIPU_API_KEY = os.environ.get("ZHIPU_API_KEY", "3742815a589f43a3a64c246a89409eaa.VyY6vmgf5MgRsLwe")
ZHIPU_API_URL = "https://open.bigmodel.cn/api/paas/v4"

# 数据路径
DATA_DIR = Path(__file__).parent.parent / "data"
BLACKLIST_PATH = DATA_DIR / "blacklist.json"
OUTPUT_DIR = DATA_DIR / "marketing"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ==================== 数据抽取 ====================

def load_high_risk_records() -> list[dict[str, Any]]:
    """加载所有高风险记录"""
    with open(BLACKLIST_PATH, "r", encoding="utf-8") as f:
        records = json.load(f)

    high_risk = [r for r in records if r.get("risk_level", "").lower() == "high"]
    logger.info(f"加载 {len(high_risk)} 条高风险记录")
    return high_risk


def pick_random_record(records: list[dict]) -> dict:
    """随机抽取一条记录"""
    if not records:
        raise ValueError("没有可用的高风险记录")
    return random.choice(records)


# ==================== 文案生成 ====================

STYLE_PROMPTS = {
    "惊恐警告风": """你是一个小红书爆款文案写手。请用【惊恐警告风】写一篇宠物食品安全预警文案。

要求：
1. 标题要极度吸睛，使用"⚠️""🚨""❗"等警告符号
2. 开头制造紧迫感和恐慌情绪
3. 用夸张但真实的语气描述危害
4. 结尾引导用户去 petmind.vip 查询
5. 全文使用大量 emoji 增强视觉冲击
6. 字数 200-300 字

数据来源：
- 品牌：{brand}
- 产品：{product}
- 问题：{violation}
- 详情：{description}
- 来源：{source}

请直接输出文案，不要有任何前缀说明。""",

    "专业科普风": """你是一个宠物营养学专家。请用【专业科普风】写一篇宠物食品安全分析文案。

要求：
1. 标题体现专业性和权威感
2. 用科学角度解释问题的成因和危害
3. 引用监管机构数据增强可信度
4. 给出理性建议，不要过度恐慌
5. 结尾引导用户去 petmind.vip 获取更多知识
6. 适当使用 emoji，保持专业调性
7. 字数 250-350 字

数据来源：
- 品牌：{brand}
- 产品：{product}
- 问题：{violation}
- 详情：{description}
- 来源：{source}

请直接输出文案，不要有任何前缀说明。""",

    "避坑指南风": """你是一个资深铲屎官博主。请用【避坑指南风】写一篇宠物食品选购避坑文案。

要求：
1. 标题像朋友间的真诚分享
2. 用"我"的视角讲述，增加亲切感
3. 分享如何识别和避免这类问题产品
4. 给出实用的选购建议
5. 结尾引导用户去 petmind.vip 自查家中猫粮狗粮
6. 使用生活化 emoji，语气轻松但认真
7. 字数 200-300 字

数据来源：
- 品牌：{brand}
- 产品：{product}
- 问题：{violation}
- 详情：{description}
- 来源：{source}

请直接输出文案，不要有任何前缀说明。""",
}


def generate_copy(style: str, record: dict) -> str:
    """调用 LLM 生成指定风格的文案"""
    prompt = STYLE_PROMPTS[style].format(
        brand=record.get("brand", "未知品牌"),
        product=record.get("product_line", "未知产品"),
        violation=record.get("violation_ingredient", "未知问题"),
        description=record.get("description", "暂无详情"),
        source=record.get("data_source", "监管机构"),
    )

    try:
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(
                f"{ZHIPU_API_URL}/chat/completions",
                headers={"Authorization": f"Bearer {ZHIPU_API_KEY}"},
                json={
                    "model": "glm-4-flash",
                    "messages": [
                        {
                            "role": "system",
                            "content": "你是一个专业的小红书宠物领域内容创作者，擅长写出高互动、高转化的爆款文案。",
                        },
                        {"role": "user", "content": prompt},
                    ],
                    "max_tokens": 800,
                    "temperature": 0.9,  # 增加创意性
                },
            )

            if resp.status_code == 200:
                return resp.json()["choices"][0]["message"]["content"].strip()
            else:
                logger.error(f"LLM API 错误: {resp.status_code}")
                return f"[生成失败: API 返回 {resp.status_code}]"

    except Exception as e:
        logger.error(f"生成文案失败: {e}")
        return f"[生成失败: {e}]"


# ==================== 输出 ====================

def save_as_markdown(record: dict, copies: dict[str, str]) -> Path:
    """保存为 Markdown 文件"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"marketing_{timestamp}.md"
    filepath = OUTPUT_DIR / filename

    md_content = f"""# 🐾 PetGuard AI 营销文案生成报告

**生成时间：** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

---

## 📋 数据来源

| 字段 | 内容 |
|------|------|
| **品牌** | {record.get('brand', '未知')} |
| **产品** | {record.get('product_line', '未知')} |
| **问题成分** | {record.get('violation_ingredient', '未知')} |
| **风险等级** | 🔴 高风险 |
| **数据来源** | {record.get('data_source', '未知')} |
| **检测日期** | {record.get('detection_date', '未知')} |
| **原文链接** | [{record.get('source_url', '无')[:50]}...]({record.get('source_url', '#')}) |

---

## 1️⃣ 惊恐警告风

{copies['惊恐警告风']}

---

## 2️⃣ 专业科普风

{copies['专业科普风']}

---

## 3️⃣ 避坑指南风

{copies['避坑指南风']}

---

> 💡 **使用建议：** 可根据发布平台和目标受众选择合适风格，或组合使用。
> 🔗 **引导链接：** https://petmind.vip
"""

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(md_content)

    return filepath


def save_as_json(record: dict, copies: dict[str, str]) -> Path:
    """保存为 JSON 文件"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"marketing_{timestamp}.json"
    filepath = OUTPUT_DIR / filename

    data = {
        "generated_at": datetime.now().isoformat(),
        "source_record": {
            "brand": record.get("brand"),
            "product_line": record.get("product_line"),
            "violation_ingredient": record.get("violation_ingredient"),
            "risk_level": record.get("risk_level"),
            "data_source": record.get("data_source"),
            "detection_date": record.get("detection_date"),
            "source_url": record.get("source_url"),
        },
        "copies": copies,
        "cta_link": "https://petmind.vip",
    }

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    return filepath


# ==================== 主流程 ====================

def main():
    logger.info("=" * 50)
    logger.info("PetGuard AI 营销内容生成机器人")
    logger.info("=" * 50)

    # 1. 加载高风险记录
    records = load_high_risk_records()

    # 2. 随机抽取一条
    record = pick_random_record(records)
    logger.info(f"选中记录: {record.get('brand')} - {record.get('product_line')}")

    # 3. 生成三种风格的文案
    copies = {}
    for style in STYLE_PROMPTS.keys():
        logger.info(f"正在生成: {style}...")
        copies[style] = generate_copy(style, record)
        logger.info(f"  ✓ {style} 完成 ({len(copies[style])} 字)")

    # 4. 保存输出
    md_path = save_as_markdown(record, copies)
    json_path = save_as_json(record, copies)

    logger.info("=" * 50)
    logger.info(f"✓ Markdown 已保存: {md_path}")
    logger.info(f"✓ JSON 已保存: {json_path}")
    logger.info("=" * 50)

    # 打印预览
    print("\n" + "=" * 50)
    print("📝 文案预览")
    print("=" * 50)
    for style, copy in copies.items():
        print(f"\n【{style}】\n{copy[:150]}...\n")


if __name__ == "__main__":
    main()
