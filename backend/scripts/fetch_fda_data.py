"""
PetGuard AI - 多源宠物食品安全数据采集脚本

数据源：
1. FDA CVM 宠物食品召回页面（精准爬取）
2. openFDA API（宽泛搜索 + 客户端智能过滤）
3. FDA GRAS 通知清单（成分安全性评估）

使用方式：
  python3 scripts/fetch_fda_data.py           # 采集并合并
  python3 scripts/fetch_fda_data.py --dry-run  # 仅预览
"""

import argparse
import json
import logging
import re
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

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
logger = logging.getLogger("fda_fetcher")

FDA_API_BASE = "https://api.fda.gov/food/enforcement.json"


# ==================== 1. FDA CVM 宠物食品召回页面爬取 ====================
def crawl_fda_cvm_recalls() -> list[dict]:
    """从 FDA CVM 宠物食品召回页面精准爬取"""
    logger.info("=" * 50)
    logger.info("1. 爬取 FDA CVM 宠物食品召回页面...")
    records = []

    try:
        with httpx.Client(timeout=30.0, follow_redirects=True) as client:
            resp = client.get(
                "https://www.fda.gov/animal-veterinary/safety-health/recalls-withdrawals",
                headers={"User-Agent": "Mozilla/5.0 (compatible; PetGuardBot/1.0)"},
            )
            if resp.status_code != 200:
                logger.error(f"  FDA CVM 页面请求失败: {resp.status_code}")
                return records

            html = resp.text

            # 提取所有召回文章链接
            links = re.findall(
                r'href="(https://www\.fda\.gov/animal-veterinary/[^"]*(?:recall|withdrawal|safety)[^"]*)"',
                html,
                re.IGNORECASE,
            )
            # 去重
            seen = set()
            unique_links = []
            for link in links:
                if link not in seen:
                    seen.add(link)
                    unique_links.append(link)

            logger.info(f"  找到 {len(unique_links)} 个召回链接")

            for link in unique_links[:30]:  # 最多爬 30 个
                try:
                    detail_resp = client.get(link, headers={"User-Agent": "Mozilla/5.0"}, timeout=15.0)
                    if detail_resp.status_code != 200:
                        continue

                    detail_html = detail_resp.text

                    # 提取标题
                    title_match = re.search(r'<title[^>]*>([^<]+)</title>', detail_html)
                    title = title_match.group(1).strip() if title_match else ""

                    # 提取正文（去除 script/style）
                    text = re.sub(r'<script[^>]*>.*?</script>', '', detail_html, flags=re.DOTALL)
                    text = re.sub(r'<style[^>]*>.*?</style>', '', text, flags=re.DOTALL)
                    text = re.sub(r'<[^>]+>', ' ', text)
                    text = re.sub(r'\s+', ' ', text).strip()

                    if title and len(text) > 50:
                        # 判断风险等级
                        risk = "medium"
                        text_lower = text.lower()
                        if any(kw in text_lower for kw in ["salmonella", "listeria", "e. coli", "death", "died", "fatal"]):
                            risk = "high"
                        elif any(kw in text_lower for kw in ["label", "undeclared", "allergen"]):
                            risk = "low"

                        records.append({
                            "data_source": "FDA",
                            "detection_date": datetime.now().strftime("%Y-%m-%d"),
                            "brand": "",
                            "product_line": title[:100],
                            "violation_ingredient": title[:100],
                            "risk_level": risk,
                            "description": text[:500],
                            "company": "",
                            "source_url": link,
                            "affected_species": "pet",
                            "crawl_time": datetime.now().isoformat(),
                        })
                        logger.info(f"  ✓ {title[:60]}...")

                    time.sleep(0.5)
                except Exception as e:
                    logger.debug(f"  跳过 {link}: {e}")
                    continue

    except Exception as e:
        logger.error(f"  FDA CVM 爬取异常: {e}")

    logger.info(f"  FDA CVM 爬取完成: {len(records)} 条")
    return records


# ==================== 2. openFDA API 批量获取 ====================
def fetch_openfda() -> list[dict]:
    """从 openFDA API 获取动物饲料相关召回"""
    logger.info("=" * 50)
    logger.info("2. 从 openFDA API 获取数据...")

    # 搜索词：聚焦在动物饲料/宠物食品特有的问题
    search_terms = [
        "aflatoxin+animal+feed",
        "salmonella+animal+feed",
        "vomitoxin+animal",
        "fumonisin+animal",
        "ethoxyquin",
        "melamine+animal",
        "pentobarbital+food",
        "vitamin+D+excess+pet",
        "dilated+cardiomyopathy+pet",
    ]

    all_records: list[dict] = []
    seen_ids: set[str] = set()

    for term in search_terms:
        try:
            url = f"{FDA_API_BASE}?search={term}&limit=50"
            logger.info(f"  搜索: {term}")
            resp = httpx.get(url, timeout=30.0)

            if resp.status_code == 200:
                data = resp.json()
                results = data.get("results", [])
                total = data.get("meta", {}).get("results", {}).get("total", 0)
                logger.info(f"    API 返回 {len(results)} 条 (总计 {total})")

                for r in results:
                    rid = r.get("event_id", "") or r.get("recall_number", "")
                    if rid and rid not in seen_ids:
                        seen_ids.add(rid)
                        all_records.append(r)

                time.sleep(0.3)
        except Exception as e:
            logger.error(f"    搜索失败: {e}")

    # 转换为 RAG 格式
    rag_records = []
    for r in all_records:
        reason = r.get("reason_for_recall", "") or ""
        desc = r.get("product_description", "") or ""
        recall_date = r.get("recall_initiation_date", "")

        if recall_date and len(recall_date) == 8:
            formatted_date = f"{recall_date[:4]}-{recall_date[4:6]}-{recall_date[6:8]}"
        else:
            formatted_date = recall_date or datetime.now().strftime("%Y-%m-%d")

        classification = r.get("classification", "")
        risk = "medium"
        if classification == "Class I":
            risk = "high"
        elif classification == "Class III":
            risk = "low"

        rag_records.append({
            "data_source": "FDA",
            "detection_date": formatted_date,
            "brand": (r.get("recalling_firm", "") or "")[:50],
            "product_line": desc[:100],
            "violation_ingredient": reason[:100],
            "risk_level": risk,
            "description": f"Product: {desc[:200]}. Reason: {reason[:200]}. Classification: {classification}",
            "company": (r.get("recalling_firm", "") or "")[:50],
            "source_url": f"https://www.fda.gov/safety/recalls-market-withdrawals-safety-alerts/{r.get('recall_number', '')}",
            "affected_species": "pet,animal",
            "recall_number": r.get("recall_number", ""),
            "classification": classification,
            "crawl_time": datetime.now().isoformat(),
        })

    logger.info(f"  openFDA 获取完成: {len(rag_records)} 条")
    return rag_records


# ==================== 3. GRAS 通知清单爬取 ====================
def crawl_fda_gras() -> list[dict]:
    """爬取 FDA GRAS 通知清单（成分安全性评估）"""
    logger.info("=" * 50)
    logger.info("3. 爬取 FDA GRAS 通知清单...")
    records = []

    try:
        with httpx.Client(timeout=30.0, follow_redirects=True) as client:
            resp = client.get(
                "https://www.fda.gov/animal-veterinary/generally-recognized-safe-gras-notification-program/current-animal-food-gras-notices-inventory",
                headers={"User-Agent": "Mozilla/5.0"},
            )
            if resp.status_code != 200:
                logger.error(f"  GRAS 页面请求失败: {resp.status_code}")
                return records

            html = resp.text

            # 提取 GRAS 通知表格中的信息
            # 通常以表格形式展示，包含物质名称、用途、目标动物、结论
            # 简化处理：提取页面中所有文本信息
            text = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL)
            text = re.sub(r'<style[^>]*>.*?</style>', '', text, flags=re.DOTALL)
            text = re.sub(r'<[^>]+>', '\n', text)
            text = re.sub(r'\n+', '\n', text).strip()

            # 提取 GRAS 通知编号和物质名称
            gras_entries = re.findall(r'GRAS Notice No\.?\s*(\d+)', text, re.IGNORECASE)
            logger.info(f"  找到 {len(gras_entries)} 个 GRAS 通知编号")

            # 提取常见的宠物食品添加剂相关信息
            additive_keywords = [
                "ethoxyquin", "BHA", "BHT", "propylene glycol",
                "menadione", "sodium selenite", "copper sulfate",
                "zinc oxide", "iron oxide", "titanium dioxide",
                "calcium propionate", "sorbic acid", "benzoic acid",
                "xanthan gum", "carrageenan", "guar gum",
                "taurine", "L-carnitine", "glucosamine",
            ]

            for kw in additive_keywords:
                if kw.lower() in text.lower():
                    # 找到关键词附近的上下文
                    idx = text.lower().find(kw.lower())
                    if idx >= 0:
                        context = text[max(0, idx - 100):idx + 300].strip()
                        context = re.sub(r'\s+', ' ', context)

                        records.append({
                            "data_source": "FDA-GRAS",
                            "detection_date": datetime.now().strftime("%Y-%m-%d"),
                            "brand": "",
                            "product_line": f"GRAS 评估: {kw}",
                            "violation_ingredient": kw,
                            "risk_level": "medium",  # GRAS 评估本身是中性的
                            "description": f"FDA GRAS 通知清单中的成分评估信息: {context[:400]}",
                            "company": "",
                            "source_url": "https://www.fda.gov/animal-veterinary/generally-recognized-safe-gras-notification-program/current-animal-food-gras-notices-inventory",
                            "affected_species": "pet,animal",
                            "crawl_time": datetime.now().isoformat(),
                        })
                        logger.info(f"  ✓ 找到 GRAS 评估: {kw}")

    except Exception as e:
        logger.error(f"  GRAS 爬取异常: {e}")

    logger.info(f"  GRAS 爬取完成: {len(records)} 条")
    return records


# ==================== 合并与保存 ====================
def merge_and_save(new_records: list[dict], dry_run: bool = False) -> int:
    """合并新记录到 blacklist.json"""
    if not new_records:
        logger.warning("没有新记录需要合并")
        return 0

    # 加载现有数据
    existing: list[dict] = []
    if BLACKLIST_PATH.exists():
        with open(BLACKLIST_PATH, "r", encoding="utf-8") as f:
            existing = json.load(f)
    logger.info(f"现有知识库: {len(existing)} 条")

    if dry_run:
        logger.info(f"\n[DRY RUN] 将新增 {len(new_records)} 条，预览前 5 条:")
        for r in new_records[:5]:
            logger.info(f"  [{r['data_source']}] [{r['risk_level']}] {r['product_line'][:60]}...")
        return 0

    # 备份
    if BLACKLIST_PATH.exists():
        shutil.copy2(BLACKLIST_PATH, BACKUP_PATH)
        logger.info(f"已备份到 {BACKUP_PATH}")

    # 去重
    existing_keys: set[str] = set()
    for r in existing:
        key = r.get("recall_number", "") or (r.get("source_url", "") + r.get("product_line", ""))
        existing_keys.add(key)

    added = 0
    for r in new_records:
        key = r.get("recall_number", "") or (r.get("source_url", "") + r.get("product_line", ""))
        if key not in existing_keys:
            existing.append(r)
            existing_keys.add(key)
            added += 1

    # 保存
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(BLACKLIST_PATH, "w", encoding="utf-8") as f:
        json.dump(existing, f, ensure_ascii=False, indent=2)

    logger.info(f"合并完成: 新增 {added} 条, 总计 {len(existing)} 条")
    return added


# ==================== 主流程 ====================
def main():
    parser = argparse.ArgumentParser(description="PetGuard AI 多源数据采集")
    parser.add_argument("--dry-run", action="store_true", help="仅预览不保存")
    args = parser.parse_args()

    logger.info("=" * 60)
    logger.info(f"PetGuard AI 多源数据采集 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 60)

    all_new: list[dict] = []

    # 1. FDA CVM 召回页面
    all_new.extend(crawl_fda_cvm_recalls())

    # 2. openFDA API
    all_new.extend(fetch_openfda())

    # 3. FDA GRAS
    all_new.extend(crawl_fda_gras())

    # 合并
    logger.info("=" * 50)
    added = merge_and_save(all_new, dry_run=args.dry_run)

    logger.info("=" * 60)
    logger.info(f"采集完成! 新增 {added} 条记录")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
