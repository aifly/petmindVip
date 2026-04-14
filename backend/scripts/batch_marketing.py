#!/usr/bin/env python3
"""
PetGuard AI - 批量营销内容生成器

批量生成一周（7天）的小红书内容，每天 1 篇，自动选择风格和数据。
输出为可直接发布的 Markdown 文件，按日期命名。
"""

import argparse
import json
import logging
import os
import random
import time
from datetime import datetime, timedelta, date
from pathlib import Path
from typing import Any

import httpx

# ==================== 配置 ====================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("batch_marketing")

ZHIPU_API_KEY = os.environ.get("ZHIPU_API_KEY", "3742815a589f43a3a64c246a89409eaa.VyY6vmgf5MgRsLwe")
ZHIPU_API_URL = "https://open.bigmodel.cn/api/paas/v4"

DATA_DIR = Path(__file__).parent.parent / "data"
BLACKLIST_PATH = DATA_DIR / "blacklist.json"
OUTPUT_DIR = DATA_DIR / "marketing_batch"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# 每天对应的风格轮换（7天一循环）
WEEKLY_STYLE_ROTATION = [
    "惊恐警告风",
    "避坑指南风",
    "专业科普风",
    "惊恐警告风",
    "避坑指南风",
    "专业科普风",
    "避坑指南风",
]

# 每天的发布时间建议
PUBLISH_TIME = [
    "晚上 8-10 点",
    "中午 12 点",
    "晚上 7 点",
    "晚上 9 点",
    "下午 2 点",
    "晚上 8 点",
    "上午 10 点",
]

# 每天的封面图建议
COVER_SUGGESTION = [
    "🔴 红色警告封面 — 大字「紧急召回」",
    "🟡 暖色封面 — 大字「猫粮避坑指南」",
    "🔵 蓝色封面 — 大字「沙门氏菌」",
    "🔴 红色封面 — 大字「紧急召回」",
    "🟡 暖色封面 — 大字「避坑指南」",
    "🔵 蓝色封面 — 大字「成分科普」",
    "🟡 暖色封面 — 大字「选购攻略」",
]

# 话题标签池
HASHTAG_POOL = {
    "惊恐警告风": [
        "#宠物食品安全 #猫粮推荐 #猫粮避坑 #宠物召回 #养猫经验 #新手养猫 #铲屎官必看 #宠物健康 #猫粮测评 #狗粮推荐",
    ],
    "专业科普风": [
        "#宠物科普 #沙门氏菌 #猫粮安全 #宠物健康知识 #科学养猫 #FDA召回 #宠物食品安全 #养猫科普 #猫粮成分 #宠物营养",
    ],
    "避坑指南风": [
        "#猫粮怎么选 #猫粮避坑指南 #宠物食品推荐 #养猫干货 #宠物安全 #猫粮测评 #铲屎官日常 #养猫必看 #宠物用品 #省钱养宠",
    ],
}


# ==================== 数据 ====================

def load_all_risk_records() -> list[dict[str, Any]]:
    """加载所有有风险的记录（high + medium）"""
    with open(BLACKLIST_PATH, "r", encoding="utf-8") as f:
        records = json.load(f)
    risk_records = [r for r in records if r.get("risk_level", "").lower() in ("high", "medium")]
    logger.info(f"加载 {len(risk_records)} 条风险记录 (high + medium)")
    return risk_records


def pick_unique_records(records: list[dict], count: int) -> list[dict]:
    """随机抽取不重复的记录"""
    if len(records) < count:
        # 如果记录不够，允许重复
        return random.choices(records, k=count)
    return random.sample(records, k=count)


# ==================== 文案生成 ====================

STYLE_PROMPTS = {
    "惊恐警告风": """你是一个小红书爆款文案写手。请用【惊恐警告风】写一篇宠物食品安全预警文案。

要求：
1. 标题要极度吸睛，使用"⚠️""🚨""❗"等警告符号，15字以内
2. 开头制造紧迫感和恐慌情绪
3. 用真实语气描述危害（不要过度夸张到失真）
4. 中间穿插具体数据和来源增强可信度
5. 结尾引导："快去 petmind.vip 查查你家猫粮"
6. 全文使用 emoji 增强视觉冲击，但不要堆砌
7. 字数 200-300 字
8. 段落之间用空行分隔，适合手机阅读

数据来源：
- 品牌：{brand}
- 产品：{product}
- 问题：{violation}
- 详情：{description}
- 来源：{source}

请直接输出纯文本文案，不要有任何前缀说明、不要用代码块包裹。""",

    "专业科普风": """你是一个宠物营养学专家。请用【专业科普风】写一篇宠物食品安全分析文案。

要求：
1. 标题体现专业性，用"科普""解读""真相"等词，15字以内
2. 用科学角度解释问题的成因和危害
3. 引用监管机构数据增强可信度
4. 给出 3-4 条实用建议
5. 结尾引导："更多宠物食品安全知识，访问 petmind.vip"
6. 适当使用 emoji（🔬📊💡），保持专业调性
7. 字数 250-350 字
8. 段落之间用空行分隔

数据来源：
- 品牌：{brand}
- 产品：{product}
- 问题：{violation}
- 详情：{description}
- 来源：{source}

请直接输出纯文本文案，不要有任何前缀说明、不要用代码块包裹。""",

    "避坑指南风": """你是一个资深铲屎官博主。请用【避坑指南风】写一篇宠物食品选购避坑文案。

要求：
1. 标题像朋友间的真诚分享，用"我""分享""经验"等词，15字以内
2. 用第一人称"我"的视角讲述，增加亲切感
3. 分享 3-5 条实用的选购建议（编号列表）
4. 语气轻松但认真，像和朋友聊天
5. 结尾引导："去 petmind.vip 自查一下你家猫粮吧"
6. 使用生活化 emoji（🐾💡👉），语气自然
7. 字数 200-300 字
8. 段落之间用空行分隔

数据来源：
- 品牌：{brand}
- 产品：{product}
- 问题：{violation}
- 详情：{description}
- 来源：{source}

请直接输出纯文本文案，不要有任何前缀说明、不要用代码块包裹。""",
}


def generate_copy(style: str, record: dict) -> str:
    """调用 LLM 生成文案"""
    # 优先使用中文字段
    brand = record.get("company_zh") or record.get("brand", "未知品牌")
    product = record.get("product_line_zh") or record.get("product_line", "未知产品")
    violation = record.get("violation_ingredient_zh") or record.get("violation_ingredient", "未知问题")
    description = record.get("description_zh") or record.get("description", "暂无详情")
    source = record.get("data_source", "监管机构")

    prompt = STYLE_PROMPTS[style].format(
        brand=brand,
        product=product,
        violation=violation,
        description=description,
        source=source,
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
                            "content": "你是一个专业的小红书宠物领域内容创作者，擅长写出高互动、高转化的爆款文案。你了解中国养宠人群的痛点和需求。",
                        },
                        {"role": "user", "content": prompt},
                    ],
                    "max_tokens": 800,
                    "temperature": 0.9,
                },
            )

            if resp.status_code == 200:
                text = resp.json()["choices"][0]["message"]["content"].strip()
                # 清理可能的 markdown 代码块包裹
                if text.startswith("```"):
                    lines = text.split("\n")
                    text = "\n".join(lines[1:-1]) if text.endswith("```") else "\n".join(lines[1:])
                return text.strip()
            else:
                logger.error(f"LLM API 错误: {resp.status_code}")
                return f"[生成失败: API 返回 {resp.status_code}]"

    except Exception as e:
        logger.error(f"生成文案失败: {e}")
        return f"[生成失败: {e}]"


# ==================== 输出 ====================

def save_daily_post(
    day_index: int,
    target_date: str,
    style: str,
    record: dict,
    copy_text: str,
) -> Path:
    """保存单日发布文件"""
    filename = f"Day{day_index + 1}_{target_date}.md"
    filepath = OUTPUT_DIR / filename

    # 品牌信息（中文优先）
    brand = record.get("company_zh") or record.get("brand", "未知")
    product = record.get("product_line_zh") or record.get("product_line", "未知")
    violation = record.get("violation_ingredient_zh") or record.get("violation_ingredient", "未知")

    # 话题标签
    hashtags = random.choice(HASHTAG_POOL.get(style, HASHTAG_POOL["避坑指南风"]))

    content = f"""# 📱 Day {day_index + 1} — {target_date}（{style}）

---

## 🖼️ 封面图

{COVER_SUGGESTION[day_index]}

## ⏰ 建议发布时间

{PUBLISH_TIME[day_index]}

## 📋 数据来源

- 品牌：{brand}
- 产品：{product}
- 问题成分：{violation}
- 来源：{record.get('data_source', '未知')}

---

## 📝 正文（直接复制）

{copy_text}

{hashtags}

---

> 💡 发布后 30 分钟内回复前 10 条评论，能显著提升推荐量。
"""

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)

    return filepath


def save_weekly_index(posts: list[dict]) -> Path:
    """保存一周内容索引"""
    filepath = OUTPUT_DIR / "README_本周内容计划.md"
    start_date = posts[0]["date"] if posts else "?"

    lines = [
        f"# 📅 PetGuard AI 一周内容计划",
        f"\n**起始日期：** {start_date}",
        f"**生成时间：** {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "\n---\n",
        "| 天数 | 日期 | 风格 | 品牌 | 发布时间 | 文件 |",
        "|------|------|------|------|----------|------|",
    ]

    for p in posts:
        lines.append(
            f"| Day {p['day']} | {p['date']} | {p['style']} | "
            f"{p['brand']} | {PUBLISH_TIME[p['day'] - 1]} | "
            f"[查看]({p['filename']}) |"
        )

    lines.extend([
        "\n---\n",
        "## 📌 发布策略\n",
        "1. **每天只发 1 篇**，不要刷屏\n",
        "2. **发布后 30 分钟内**回复前 10 条评论\n",
        "3. **互动高的笔记**可以用薯条加热（100-300元）\n",
        "4. **周末流量最大**，把最好的内容放在周五/周六\n",
        "5. **封面图统一风格**，建立账号辨识度\n",
        "\n> 🔗 所有文案引导用户访问：https://petmind.vip\n",
    ])

    with open(filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    return filepath


# ==================== 主流程 ====================

def generate_batch(days: int = 7):
    """批量生成多天内容"""
    logger.info("=" * 60)
    logger.info(f"PetGuard AI 批量营销内容生成器 — {days} 天")
    logger.info("=" * 60)

    # 1. 加载数据
    records = load_all_risk_records()

    # 2. 抽取不重复的记录
    selected = pick_unique_records(records, days)
    logger.info(f"已抽取 {len(selected)} 条不重复记录")

    # 3. 逐天生成
    posts = []
    today = date.today()

    for i in range(days):
        target_date = (today + timedelta(days=i)).isoformat()
        style = WEEKLY_STYLE_ROTATION[i % len(WEEKLY_STYLE_ROTATION)]
        record = selected[i]

        brand = record.get("company_zh") or record.get("brand", "?")
        logger.info(f"\n--- Day {i + 1}: {target_date} | {style} | {brand} ---")

        # 生成文案
        copy_text = generate_copy(style, record)
        logger.info(f"  ✓ 文案生成完成 ({len(copy_text)} 字)")

        # 保存
        filepath = save_daily_post(i, target_date, style, record, copy_text)
        logger.info(f"  ✓ 已保存: {filepath.name}")

        posts.append({
            "day": i + 1,
            "date": target_date,
            "style": style,
            "brand": brand,
            "filename": filepath.name,
        })

        # 避免频繁调用 API，间隔 2 秒
        if i < days - 1:
            time.sleep(2)

    # 4. 保存索引
    index_path = save_weekly_index(posts)
    logger.info(f"\n✓ 一周内容索引: {index_path}")

    # 5. 打印摘要
    print("\n" + "=" * 60)
    print("📋 一周内容摘要")
    print("=" * 60)
    for p in posts:
        print(f"  Day {p['day']} | {p['date']} | {p['style']} | {p['brand']}")
    print("=" * 60)
    print(f"\n📁 所有文件保存在: {OUTPUT_DIR}")
    print(f"📖 打开 README_本周内容计划.md 查看完整计划")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="批量生成小红书营销内容")
    parser.add_argument("-d", "--days", type=int, default=7, help="生成天数（默认7天）")
    args = parser.parse_args()
    generate_batch(args.days)
