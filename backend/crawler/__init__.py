"""
PetGuard AI - 爬虫模块

提供 FDA 召回数据抓取和 LLM 结构化解析功能。
"""

from crawler.fda_crawler import FDACrawler
from crawler.structure_agent import StructureAgent

__all__ = ["FDACrawler", "StructureAgent"]
