"""
PetGuard AI - 知识库数据中英文翻译脚本

用智谱 AI 将 blacklist.json 中的英文描述翻译为中文，
同时保留英文原文，方便用户对照查看。

使用方式：
  python3 scripts/translate_knowledge.py           # 翻译所有未翻译的记录
  python3 scripts/translate_knowledge.py --dry-run  # 仅预览
"""

import argparse
import json
import logging
import os
import time
from datetime import datetime
from pathlib import Path

import httpx

# ==================== 配置 ====================
DATA_DIR = Path("/app/data")
BLACKLIST_PATH = DATA_DIR / "blacklist.json"
BACKUP_PATH = DATA_DIR / "blacklist_backup.json"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[logging.StreamHandler()],
)
logger = logging.getLogger("translator")

ZHIPU_API_KEY = os.environ.get("ZHIPU_API_KEY", "")
ZHIPU_API_URL = os.environ.get("ZHIPU_API_URL", "https://open.bigmodel.cn/api/paas/v4")


def needs_translation(text: str) -> bool:
    """判断文本是否需要翻译（包含较多英文字符）"""
    if not text:
        return False
    # 如果已经有中文描述，跳过
    chinese_chars = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
    if chinese_chars > 10:
        return False
    # 如果英文字符占比较高，需要翻译
    english_chars = sum(1 for c in text if c.isascii() and c.isalpha())
    return english_chars > 20


def translate_batch(texts: list[str]) -> list[str]:
    """批量翻译文本（每次最多 10 条，避免超出 token 限制）"""
    if not texts:
        return []

    # 构建翻译请求
    items_text = "\n\n".join(
        f"[{i+1}] {t}" for i, t in enumerate(texts)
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
                            "content": (
                                "你是一个专业的宠物食品安全翻译专家。将以下英文翻译为中文。\n"
                                "要求：\n"
                                "1. 保持专业术语的准确性（如 Salmonella 译为沙门氏菌，Aflatoxin 译为黄曲霉毒素）\n"
                                "2. 品牌名和产品名保留英文原文\n"
                                "3. 严格按 [编号] 前缀的格式返回，每个编号对应一条翻译\n"
                                "4. 只返回翻译结果，不要添加任何解释\n"
                                "5. 如果原文已经是中文，直接返回原文\n"
                            ),
                        },
                        {
                            "role": "user",
                            "content": items_text,
                        },
                    ],
                    "max_tokens": 2048,
                    "temperature": 0.1,
                },
            )

            if resp.status_code == 200:
                content = resp.json()["choices"][0]["message"]["content"].strip()
                # 解析返回的编号格式
                translations = []
                for line in content.split("\n"):
                    line = line.strip()
                    if not line:
                        continue
                    # 提取 [N] 后面的内容
                    if line.startswith("[") and "]" in line:
                        idx_end = line.index("]") + 1
                        translated = line[idx_end:].strip()
                        if translated:
                            translations.append(translated)
                    else:
                        translations.append(line)

                return translations
            else:
                logger.error(f"翻译 API 错误: {resp.status_code} - {resp.text[:200]}")
                return [""] * len(texts)

    except Exception as e:
        logger.error(f"翻译请求失败: {e}")
        return [""] * len(texts)


def main():
    parser = argparse.ArgumentParser(description="翻译知识库数据为中文")
    parser.add_argument("--dry-run", action="store_true", help="仅预览不保存")
    parser.add_argument("--batch-size", type=int, default=5, help="每批翻译条数")
    args = parser.parse_args()

    if not ZHIPU_API_KEY:
        logger.error("未设置 ZHIPU_API_KEY 环境变量")
        return

    logger.info("=" * 60)
    logger.info(f"PetGuard AI 知识库翻译 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 60)

    # 加载数据
    with open(BLACKLIST_PATH, "r", encoding="utf-8") as f:
        records = json.load(f)

    logger.info(f"总记录数: {len(records)}")

    # 找出需要翻译的记录
    needs_trans = []
    for i, r in enumerate(records):
        desc = r.get("description", "")
        violation = r.get("violation_ingredient", "")
        product = r.get("product_line", "")

        if needs_translation(desc) or needs_translation(violation):
            needs_trans.append(i)

    logger.info(f"需要翻译的记录: {len(needs_trans)} 条")

    if not needs_trans:
        logger.info("所有记录已有中文，无需翻译")
        return

    if args.dry_run:
        logger.info("[DRY RUN] 以下记录需要翻译:")
        for i in needs_trans[:5]:
            r = records[i]
            logger.info(f"  [{i}] {r.get('product_line', '')[:60]}...")
            logger.info(f"      {r.get('description', '')[:80]}...")
        return

    # 备份
    import shutil
    shutil.copy2(BLACKLIST_PATH, BACKUP_PATH)
    logger.info(f"已备份到 {BACKUP_PATH}")

    # 分批翻译
    batch_size = args.batch_size
    translated_count = 0

    for batch_start in range(0, len(needs_trans), batch_size):
        batch_indices = needs_trans[batch_start:batch_start + batch_size]
        batch_num = batch_start // batch_size + 1
        total_batches = (len(needs_trans) + batch_size - 1) // batch_size

        logger.info(f"翻译批次 {batch_num}/{total_batches} ({len(batch_indices)} 条)...")

        # 准备翻译文本
        texts_to_translate = []
        for i in batch_indices:
            r = records[i]
            desc = r.get("description", "") or ""
            violation = r.get("violation_ingredient", "") or ""
            product = r.get("product_line", "") or ""

            # 组合需要翻译的内容
            combined = f"Product: {product}\nViolation: {violation}\nDescription: {desc}"
            texts_to_translate.append(combined)

        # 调用翻译 API
        translations = translate_batch(texts_to_translate)

        # 更新记录
        for j, i in enumerate(batch_indices):
            if j < len(translations) and translations[j]:
                trans = translations[j]
                r = records[i]

                # 保存英文原文
                if not r.get("description_en"):
                    r["description_en"] = r.get("description", "")
                if not r.get("violation_ingredient_en"):
                    r["violation_ingredient_en"] = r.get("violation_ingredient", "")
                if not r.get("product_line_en"):
                    r["product_line_en"] = r.get("product_line", "")

                # 解析翻译结果，更新对应字段
                lines = trans.split("\n")
                for line in lines:
                    line = line.strip()
                    if line.lower().startswith("product:"):
                        r["product_line"] = line.split(":", 1)[1].strip()
                    elif line.lower().startswith("violation:"):
                        r["violation_ingredient"] = line.split(":", 1)[1].strip()
                    elif line.lower().startswith("description:"):
                        r["description"] = line.split(":", 1)[1].strip()

                translated_count += 1

        logger.info(f"  已翻译 {len(translations)} 条")

        # 避免触发 API 限流
        if batch_start + batch_size < len(needs_trans):
            time.sleep(1)

    # 保存
    with open(BLACKLIST_PATH, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)

    logger.info("=" * 60)
    logger.info(f"翻译完成! 共翻译 {translated_count} 条记录")
    logger.info(f"数据已保存到 {BLACKLIST_PATH}")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
