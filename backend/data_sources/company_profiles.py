"""
==============================================================================
Institutional Company Knowledge & Profile Registry (Lazy Indexed JSONL — PL-743.1)
==============================================================================
Stores verified North American corporate profiles in `backend/data/company_profiles.jsonl`
with an O(1) byte-offset index (`company_profiles.idx.json`) so importing this module adds
~0 MB to worker RSS heap RAM. Profiles load on demand into `BoundedTTLCache` (24h TTL).
==============================================================================
"""

from __future__ import annotations

import collections.abc
import json
import logging
import pathlib
import re
import threading
import urllib.parse
from typing import Any, Dict, Iterator, Optional, Tuple

from backend.core.resilience import BoundedTTLCache, fetch_json_resilient

logger = logging.getLogger(__name__)

_DATA_DIR = pathlib.Path(__file__).resolve().parent.parent / "data"
_PROFILES_JSONL_PATH = _DATA_DIR / "company_profiles.jsonl"
_PROFILES_IDX_PATH = _DATA_DIR / "company_profiles.idx.json"

_RAW_PROFILE_CACHE: BoundedTTLCache[str, Dict[str, Any]] = BoundedTTLCache(
    name="company_profiles_raw", max_size=256, default_ttl=86400.0
)
_RENDERED_PROFILE_CACHE: BoundedTTLCache[str, Dict[str, Any]] = BoundedTTLCache(
    name="company_profiles_rendered", max_size=256, default_ttl=86400.0
)


class LazyProfileRegistry(collections.abc.Mapping):
    """Read-only Mapping backed by indexed UTF-8 JSONL + BoundedTTLCache (zero eager RAM load)."""

    def __init__(
        self,
        jsonl_path: pathlib.Path = _PROFILES_JSONL_PATH,
        idx_path: pathlib.Path = _PROFILES_IDX_PATH,
        cache: BoundedTTLCache[str, Dict[str, Any]] = _RAW_PROFILE_CACHE,
    ) -> None:
        self._jsonl_path = jsonl_path
        self._idx_path = idx_path
        self._cache = cache
        self._lock = threading.RLock()
        self._index: Optional[Dict[str, Tuple[int, int]]] = None

    def _scan_offsets(self) -> Dict[str, Tuple[int, int]]:
        offsets: Dict[str, Tuple[int, int]] = {}
        if not self._jsonl_path.exists():
            return offsets
        with self._jsonl_path.open("rb") as fh:
            while True:
                offset = fh.tell()
                raw = fh.readline()
                if not raw:
                    break
                stripped = raw.strip()
                if not stripped:
                    continue
                rec = json.loads(stripped.decode("utf-8"))
                sym = str(rec.get("symbol", "")).upper().strip()
                if sym:
                    offsets[sym] = (offset, len(raw))
        return offsets

    def _ensure_index(self) -> Dict[str, Tuple[int, int]]:
        with self._lock:
            if self._index is not None:
                return self._index
            if self._idx_path.exists() and self._jsonl_path.exists():
                try:
                    raw_idx = json.loads(self._idx_path.read_text(encoding="utf-8"))
                    parsed = {str(k).upper(): (int(v[0]), int(v[1])) for k, v in raw_idx.items()}
                    expected_end = max((off + ln for off, ln in parsed.values()), default=0)
                    if expected_end == self._jsonl_path.stat().st_size:
                        self._index = parsed
                        return self._index
                except Exception as exc:
                    logger.debug("Rebuilding profile offset index in memory: %s", exc)
            self._index = self._scan_offsets()
            return self._index

    def _read_record(self, symbol: str) -> Optional[Dict[str, Any]]:
        loc = self._ensure_index().get(symbol)
        if loc is None:
            return None
        offset, length = loc

        def _load() -> Optional[Dict[str, Any]]:
            with self._jsonl_path.open("rb") as fh:
                fh.seek(offset)
                raw = fh.read(length)
            rec = json.loads(raw.decode("utf-8").strip())
            rec.pop("symbol", None)
            return rec

        return self._cache.get_or_load(symbol, _load)

    def __contains__(self, key: object) -> bool:
        return isinstance(key, str) and key.upper().strip() in self._ensure_index()

    def __getitem__(self, key: str) -> Dict[str, Any]:
        rec = self._read_record(str(key).upper().strip())
        if rec is None:
            raise KeyError(key)
        return rec

    def __iter__(self) -> Iterator[str]:
        return iter(self._ensure_index())

    def __len__(self) -> int:
        return len(self._ensure_index())


COMPANY_PROFILES_REGISTRY: LazyProfileRegistry = LazyProfileRegistry()


class CompanyProfileEngine:
    """Institutional Company Profile Engine with lazy JSONL lookup + dynamic Yahoo/Wikipedia fallback."""

    _PROFILE_CACHE = _RENDERED_PROFILE_CACHE

    @classmethod
    def get_profile(cls, symbol: str, lang: str = "en") -> Dict[str, Any]:
        if not symbol or not symbol.strip():
            return cls._empty_profile("UNKNOWN", lang)

        symbol_clean = symbol.strip().upper()
        cache_key = f"{symbol_clean}_{lang}"

        def _load_profile() -> Dict[str, Any]:
            if symbol_clean in COMPANY_PROFILES_REGISTRY:
                reg = COMPANY_PROFILES_REGISTRY[symbol_clean]
                return {
                    "symbol": symbol_clean,
                    "company_name": reg["name"],
                    "sector": reg["sector"],
                    "company_background": reg["background"].get(lang, reg["background"]["en"]),
                    "growth_catalysts": reg["catalysts"].get(lang, reg["catalysts"]["en"]),
                    "key_catalysts": reg["catalysts"].get(lang, reg["catalysts"]["en"]),
                    "revenue_drivers": reg["revenue_drivers"].get(lang, reg["revenue_drivers"]["en"]),
                    "is_institutional_verified": True,
                }
            return cls._generate_dynamic_profile(symbol_clean, lang)

        res = cls._PROFILE_CACHE.get_or_load(cache_key, _load_profile)
        return res if res is not None else cls._empty_profile(symbol_clean, lang)

    @classmethod
    def _generate_dynamic_profile(cls, symbol: str, lang: str = "en") -> Dict[str, Any]:
        is_ca = symbol.endswith(".TO") or symbol.endswith(".V")
        country = "Canadian" if is_ca else "US"
        clean_sym = symbol.replace(".TO", "").replace(".V", "").replace("-B", "").replace("-A", "")
        company_name = symbol
        sector_text = "Technology" if not is_ca else "Energy & Industrials"
        industry_text = "Diversified Equities"

        s_url = (
            "https://query2.finance.yahoo.com/v1/finance/search"
            f"?q={urllib.parse.quote(symbol)}&quotesCount=1&newsCount=0"
        )
        s_data = fetch_json_resilient(s_url, host_key="yahoo_search", timeout=3.5, retries=0)
        if isinstance(s_data, dict) and s_data.get("quotes"):
            q = s_data["quotes"][0]
            company_name = q.get("longname") or q.get("shortname") or company_name
            sector_text = q.get("sectorDisp") or q.get("sector") or sector_text
            industry_text = q.get("industryDisp") or q.get("industry") or industry_text

        wiki_summary = None
        wiki_headers = {"User-Agent": "PrismLoopApp/1.0 (contact@prismloop.io)"}
        queries = [
            company_name,
            company_name.replace(", Inc.", "").replace(" Inc.", "").replace(" Corporation", "").replace(" Company", "").replace(" Ltd.", ""),
            f"{clean_sym} company",
            clean_sym,
        ]
        for query in queries:
            sw_url = f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={urllib.parse.quote(query)}&utf8=&format=json"
            sw_data = fetch_json_resilient(sw_url, host_key="wikipedia_api", timeout=3.0, retries=0, extra_headers=wiki_headers)
            sr = (sw_data or {}).get("query", {}).get("search", []) if isinstance(sw_data, dict) else []
            if not sr:
                continue
            sum_url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(sr[0]['title'])}"
            sum_data = fetch_json_resilient(sum_url, host_key="wikipedia_api", timeout=3.0, retries=0, extra_headers=wiki_headers)
            ext = sum_data.get("extract") if isinstance(sum_data, dict) else None
            if ext and len(ext) > 50 and "disambiguation" not in ext.lower() and "may refer to" not in ext.lower():
                wiki_summary = ext
                break

        if wiki_summary:
            sentences = [s.strip() for s in re.split(r"(?<=[.!?]) +", wiki_summary) if len(s.strip()) > 10]
            curated_en = " ".join(sentences[:3])
            if not curated_en.endswith("."):
                curated_en += "."
            summary_map = {
                "zh": f"{company_name} 是知名 {country} 行业企业（所属板块：{sector_text}，细分行业：{industry_text}）。核心主营业务概况：{curated_en}",
                "hybrid": f"{company_name} 为核心 {country} 企业（所属板块：{sector_text} | {industry_text}）。Business Overview: {curated_en}",
            }
            curated_summary = summary_map.get(lang, curated_en)
        else:
            fallback_map = {
                "zh": f"{company_name} 是具有代表性的 {country} 上市企业，专注于 {sector_text}（{industry_text}）核心赛道，拥有稳固的商业运营模式与行业竞争力。",
                "hybrid": f"{company_name} 为优质 {country} 上市企业，专注于 {sector_text}（{industry_text}）核心赛道，具备强劲商业护城河与经常性运营现金流。",
            }
            curated_summary = fallback_map.get(
                lang,
                f"{company_name} is a premier {country} enterprise operating within the {sector_text} ({industry_text}) sector, maintaining an established market presence, durable customer relationships, and resilient operational cash flows.",
            )

        templates = {
            "zh": (
                [f"{company_name} 在 {industry_text} 核心目标市场的渗透率与市占率稳步提升", "运营杠杆与供应链协同优化带来的营业利润率与自由现金流持续扩张", f"受益于 {sector_text} 行业结构性顺风与客户长周期采购需求增长"],
                [f"核心 {industry_text} 产品与解决方案销售（占主要营收比重）", "高附加值增值服务与长期客户维护经常性收入", "新市场拓展、数字化渠道与国际区域多元化增长"],
            ),
            "hybrid": (
                [f"{company_name} 核心产品市场渗透与市占率提升 ({industry_text} Market Share Expansion)", "规模效应推动营业利润率与自由现金流增长 (Operating Leverage & FCF)", f"行业结构性顺风与长周期订单需求 ({sector_text} Structural Tailwinds)"],
                [f"Core {industry_text} Products & Solutions 主营产品与服务 (核心营收来源)", "Value-Added Recurring Services 增值与长期支持服务", "Geographic & Digital Channel Expansion 新渠道与区域扩张"],
            ),
            "en": (
                [f"Market share gains and customer adoption across core {industry_text} product lines", "Operating leverage and supply chain efficiency driving free cash flow margin expansion", f"Structural multi-year tailwinds and growing institutional demand within {sector_text}"],
                [f"Core {industry_text} Offerings & Solutions (Primary Revenue Driver)", "Value-Added Recurring Support & Lifecycle Services", "Geographic Footprint & Direct Sales Channel Expansion"],
            ),
        }
        catalysts, drivers = templates.get(lang, templates["en"])
        return {
            "symbol": symbol,
            "company_name": company_name,
            "sector": f"{sector_text} ({industry_text})",
            "company_background": curated_summary,
            "growth_catalysts": catalysts,
            "key_catalysts": catalysts,
            "revenue_drivers": drivers,
            "is_institutional_verified": False,
        }

    @classmethod
    def _empty_profile(cls, symbol: str, lang: str = "en") -> Dict[str, Any]:
        return {
            "symbol": symbol,
            "company_name": symbol,
            "sector": "Diversified Equities",
            "company_background": "No corporate background data available." if lang == "en" else "暂无公司背景信息。",
            "growth_catalysts": [],
            "key_catalysts": [],
            "revenue_drivers": [],
            "is_institutional_verified": False,
        }
