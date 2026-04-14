"""
PetGuard AI - 知识库数据中文翻译脚本 v2

改进策略：
- 逐字段翻译，每个字段独立请求，避免解析复杂度
- 使用 JSON 格式返回，确保解析可靠
- 翻译结果存入 *_zh 字段，保留英文原文
- 支持断点续传（已翻译的跳过）

使用方式：
  python3 scripts/translate_knowledge_v2.py
"""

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
BACKUP_PATH = DATA_DIR / "blacklist_backup_before_translate.json"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[logging.StreamHandler()],
)
logger = logging.getLogger("translator_v2")

ZHIPU_API_KEY = os.environ.get("ZHIPU_API_KEY", "")
ZHIPU_API_URL = os.environ.get("ZHIPU_API_URL", "https://open.bigmodel.cn/api/paas/v4")

# 需要翻译的字段
TRANSLATABLE_FIELDS = [
    "title",
    "description",
    "violation_ingredient",
    "product_line",
    "company",
    "affected_species",
    "data_source",
]

# 字段翻译提示
FIELD_PROMPTS = {
    "title": "标题",
    "description": "详细描述",
    "violation_ingredient": "违规成分名称",
    "product_line": "产品线/产品名称",
    "company": "公司/企业名称",
    "affected_species": "受影响的动物种类",
    "data_source": "数据来源机构名",
}


def needs_translation(text: str) -> bool:
    """判断文本是否需要翻译"""
    if not text or not text.strip():
        return False
    text = text.strip()
    # 如果已经有较多中文，不需要翻译
    chinese_chars = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
    if chinese_chars > 5:
        return False
    # 如果英文字符较少，可能不需要翻译
    english_chars = sum(1 for c in text if c.isascii() and c.isalpha())
    return english_chars > 3


def translate_single_field(field_name: str, text: str) -> str:
    """翻译单个字段"""
    field_desc = FIELD_PROMPTS.get(field_name, field_name)

    prompt = (
        f"请将以下宠物食品安全相关的{field_desc}从英文翻译为中文。\n"
        f"要求：\n"
        f"1. 专业术语准确（如 Salmonella→沙门氏菌，Aflatoxin→黄曲霉毒素）\n"
        f"2. 品牌名和专有名词保留英文\n"
        f"3. 只返回翻译结果，不要加引号或解释\n"
        f"4. 如果已经是中文，直接返回原文\n\n"
        f"原文：{text}"
    )

    try:
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(
                f"{ZHIPU_API_URL}/chat/completions",
                headers={"Authorization": f"Bearer {ZHIPU_API_KEY}"},
                json={
                    "model": "glm-4-flash",
                    "messages": [
                        {"role": "system", "content": "你是宠物食品安全领域的专业翻译。只返回翻译结果，不加任何格式或解释。"},
                        {"role": "user", "content": prompt},
                    ],
                    "max_tokens": 512,
                    "temperature": 0.1,
                },
            )

            if resp.status_code == 200:
                result = resp.json()["choices"][0]["message"]["content"].strip()
                # 去掉可能的引号包裹
                if (result.startswith('"') and result.endswith('"')) or \
                   (result.startswith("'") and result.endswith("'")):
                    result = result[1:-1]
                return result
            else:
                logger.error(f"API 错误 {resp.status_code}: {resp.text[:200]}")
                return ""

    except Exception as e:
        logger.error(f"翻译失败: {e}")
        return ""


def translate_record_batch(records: list[dict], indices: list[int]) -> int:
    """批量翻译一组记录的所有字段"""
    translated = 0

    for idx in indices:
        record = records[idx]

        for field in TRANSLATABLE_FIELDS:
            zh_field = f"{field}_zh"

            # 已翻译的跳过
            if record.get(zh_field):
                continue

            value = record.get(field, "")
            if not needs_translation(value):
                # 不需要翻译的也标记一下，避免重复检查
                record[zh_field] = value
                continue

            # 翻译
            translated_text = translate_single_field(field, value)
            if translated_text:
                record[zh_field] = translated_text
                translated += 1
                logger.info(f"  [{idx}] {field}: {value[:50]}... → {translated_text[:50]}...")
            else:
                logger.warning(f"  [{idx}] {field} 翻译失败: {value[:50]}...")

            # 避免限流
            time.sleep(0.3)

    return translated


def main():
    if not ZHIPU_API_KEY:
        logger.error("未设置 ZHIPU_API_KEY 环境变量")
        return

    logger.info("=" * 60)
    logger.info(f"PetGuard AI 知识库翻译 v2 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 60)

    # 加载数据
    with open(BLACKLIST_PATH, "r", encoding="utf-8") as f:
        records = json.load(f)

    total = len(records)
    logger.info(f"总记录数: {total}")

    # 统计需要翻译的
    need_translate = []
    for i, r in enumerate(records):
        has_any_zh = any(r.get(f"{f}_zh") for f in TRANSLATABLE_FIELDS)
        has_en = any(needs_translation(r.get(f, "")) for f in TRANSLATABLE_FIELDS)
        if not has_any_zh and has_en:
            need_translate.append(i)

    logger.info(f"需要翻译的记录: {len(need_translate)} 条")
    logger.info(f"已翻译/无需翻译的记录: {total - len(need_translate)} 条")

    if not need_translate:
        logger.info("所有记录已翻译完成！")
        return

    # 备份
    import shutil
    shutil.copy2(BLACKLIST_PATH, BACKUP_PATH)
    logger.info(f"已备份到 {BACKUP_PATH}")

    # 分批翻译（每批5条记录）
    batch_size = 5
    total_translated = 0

    for batch_start in range(0, len(need_translate), batch_size):
        batch_indices = need_translate[batch_start:batch_start + batch_size]
        batch_num = batch_start // batch_size + 1
        total_batches = (len(need_translate) + batch_size - 1) // batch_size

        logger.info(f"--- 批次 {batch_num}/{total_batches} ({len(batch_indices)} 条) ---")

        count = translate_record_batch(records, batch_indices)
        total_translated += count

        # 每批保存一次，防止中断丢失
        with open(BLACKLIST_PATH, "w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2)

        logger.info(f"  本批翻译 {count} 个字段，累计 {total_translated} 个字段")

        # 批次间暂停
        if batch_start + batch_size < len(need_translate):
            time.sleep(1)

    logger.info("=" * 60)
    logger.info(f"翻译完成! 共翻译 {total_translated} 个字段")
    logger.info(f"数据已保存到 {BLACKLIST_PATH}")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
