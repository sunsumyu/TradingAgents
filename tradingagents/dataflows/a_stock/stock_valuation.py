"""估值分析（Phase 15.02）— 东财数据中心 个股估值时序。

数据源（东财 datacenter-web，2026-09-29 实测核实，code=0）：

* ``RPT_VALUEANALYSIS_DET``  个股估值分析  https://data.eastmoney.com/gzfx/detail.html

已核验字段（2026-09-29 实测，个股过滤 ``(SECURITY_CODE="600519")`` 1061+ 页）：

* 市值字段（``TOTAL_MARKET_CAP``/``NOTLIMITED_MARKETCAP_A``）为 **元** →
  本模块输出 **亿元**（``/1e8``，2 位小数）。
* 股本字段（``TOTAL_SHARES``/``FREE_SHARES_A``）为 **股** → 输出 **亿股**
  （``/1e8``，2 位小数）。
* ``CHANGE_RATE`` 为 **百分数**（如 -0.667 = -0.67%），直接 2 位小数输出。
* 估值比率（``PE_TTM``/``PE_LAR``/``PB_MRQ``/``PCF_OCF_LAR``/``PCF_OCF_TTM``/
  ``PS_TTM``/``PEG_CAR``）无量纲，原值 2 位小数输出。
* 报表按 ``TRADE_DATE`` 降序（最近交易日在前）。
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

from .http_client import default_client

_DC_WEB = "https://datacenter-web.eastmoney.com/api/data/v1/get"


def _dc_get(
    report_name: str,
    *,
    filter_str: str = "",
    sort_columns: str = "",
    sort_types: str = "-1",
    page_size: int = 50,
    retries: int = 3,
) -> list[dict]:
    """东财 datacenter-web 单页查询（代理绕过 + 重试，网络异常降级为空）。"""
    params = {
        "reportName": report_name,
        "columns": "ALL",
        "filter": filter_str,
        "pageNumber": "1",
        "pageSize": str(max(1, page_size)),
        "sortColumns": sort_columns,
        "sortTypes": sort_types,
        "source": "WEB",
        "client": "WEB",
    }
    last_exc: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            j = default_client.get(_DC_WEB, params=params, timeout=20).json()
            if j.get("code") == 0 and j.get("result"):
                return j["result"].get("data") or []
            return []
        except Exception as exc:  # noqa: BLE001 — 网络层异常统一降级为空
            last_exc = exc
            if attempt < retries:
                time.sleep(attempt)
    if last_exc is not None:  # pragma: no cover - exercised only on network failure
        print(f"[stock_valuation] {report_name} failed: {last_exc}")
    return []


def _to_float(v: Any) -> float | None:
    try:
        if v is None or v == "":
            return None
        return float(v)
    except (TypeError, ValueError):
        return None


def _yi(v: Any) -> str:
    """元 → 亿元字符串（2 位小数）；空值 → ``-``。"""
    f = _to_float(v)
    return "-" if f is None else f"{f / 1e8:.2f}"


def _yi_share(v: Any) -> str:
    """股 → 亿股字符串（2 位小数）；空值 → ``-``。"""
    f = _to_float(v)
    return "-" if f is None else f"{f / 1e8:.2f}"


def _num2(v: Any) -> str:
    """数值 → 2 位小数字符串（不再换算）；空值 → ``-``。"""
    f = _to_float(v)
    return "-" if f is None else f"{f:.2f}"


def _d(v: Any) -> str:
    return str(v)[:10] if v else "-"


def get_valuation_analysis(ticker: str, page_size: int = 30) -> str:
    """个股估值分析时序（东财 RPT_VALUEANALYSIS_DET，按交易日降序）。

    Args:
        ticker: 个股代码（6 位）。
        page_size: 返回最近 N 个交易日。

    Returns:
        Markdown 管道表（供 ``_parse_valuation_analysis`` 解析）。
    """
    t = str(ticker or "").strip()
    if not t:
        return "# 估值分析 | 暂无数据\n\n⚠️ 需指定个股代码。"
    rows = _dc_get(
        "RPT_VALUEANALYSIS_DET",
        filter_str=f'(SECURITY_CODE="{t}")',
        sort_columns="TRADE_DATE",
        sort_types="-1",
        page_size=page_size,
    )
    if not rows:
        return f"# 估值分析 | {t} | 暂无数据\n\n⚠️ 东财 RPT_VALUEANALYSIS_DET 无数据。"
    lines = []
    for r in rows:
        lines.append(" | ".join([
            _d(r.get("TRADE_DATE")),
            _num2(r.get("CLOSE_PRICE")),
            _num2(r.get("CHANGE_RATE")),
            _yi(r.get("TOTAL_MARKET_CAP")),
            _yi(r.get("NOTLIMITED_MARKETCAP_A")),
            _yi_share(r.get("TOTAL_SHARES")),
            _yi_share(r.get("FREE_SHARES_A")),
            _num2(r.get("PE_TTM")),
            _num2(r.get("PE_LAR")),
            _num2(r.get("PB_MRQ")),
            _num2(r.get("PCF_OCF_TTM")),
            _num2(r.get("PS_TTM")),
            _num2(r.get("PEG_CAR")),
        ]))
    return "\n".join([
        "# 估值分析",
        "# Source: 东财 datacenter RPT_VALUEANALYSIS_DET",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "日期 | 收盘价 | 涨跌幅% | 总市值(亿) | 流通市值(亿) | 总股本(亿股) | 流通股本(亿股) | PE(TTM) | PE(静) | PB(MRQ) | PCF(TTM) | PS(TTM) | PEG",
        *lines,
    ])
