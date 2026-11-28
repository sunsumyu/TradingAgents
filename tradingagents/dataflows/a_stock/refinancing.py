"""再融资（Phase 15.02）— 东财数据中心 增发（SEO）+ 配股。

数据源（东财 datacenter-web，2026-09-29 实测核实，全部 code=0）：

* ``RPT_SEO_DETAIL``      增发（公开/定向）明细  https://data.eastmoney.com/zrz/  （增发页）
* ``RPT_IPO_ALLOTMENT``   配股明细              https://data.eastmoney.com/zrz/pg.html

已核验字段（2026-09 实测）：

* 金额字段（``TOTAL_RAISE_FUNDS``/``NET_RAISE_FUNDS``）为 **元**，本模块输出
  统一换算为 **亿元**（``/1e8``，2 位小数）。
* 股数字段（``ISSUE_NUM``/``CHANGE_SHARES``…）为 **股**，本模块输出为 **万股**
  （``/1e4``，2 位小数）。
* 增发 ``SEO_TYPE``：``"1"`` = 定向增发，``"2"`` = 公开增发（与 akshare 映射一致）。
* 配股 ``PLACING_RATIO`` 为「每 10 股可配股数」（如 4 = 10 配 4）。
* 报表按发行/股权登记日降序；``ticker`` 为空则返回全市场最近记录。
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

from .http_client import default_client

_DC_WEB = "https://datacenter-web.eastmoney.com/api/data/v1/get"

_SEO_TYPE_MAP = {"1": "定向增发", "2": "公开增发"}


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
        print(f"[refinancing] {report_name} failed: {last_exc}")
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


def _wan(v: Any) -> str:
    """股 → 万股字符串（2 位小数）；空值 → ``-``。"""
    f = _to_float(v)
    return "-" if f is None else f"{f / 1e4:.2f}"


def _price(v: Any) -> str:
    f = _to_float(v)
    return "-" if f is None else f"{f:.2f}"


def _d(v: Any) -> str:
    return str(v)[:10] if v else "-"


# ---------------------------------------------------------------------------
# 增发（SEO）
# ---------------------------------------------------------------------------

def get_seo_detail(ticker: str = "", page_size: int = 50) -> str:
    """增发明细（东财 RPT_SEO_DETAIL，按发行日降序）。

    Args:
        ticker: 个股代码（6 位）；空则全市场。
        page_size: 返回前 N 条。

    Returns:
        Markdown 管道表（供 ``_parse_seo_detail`` 解析）。
    """
    filt = f'(SECURITY_CODE="{ticker.strip()}")' if ticker.strip() else ""
    rows = _dc_get(
        "RPT_SEO_DETAIL",
        filter_str=filt,
        sort_columns="ISSUE_DATE",
        sort_types="-1",
        page_size=page_size,
    )
    if not rows:
        scope = ticker or "全市场"
        return f"# 增发明细 | {scope} | 暂无数据\n\n⚠️ 东财 RPT_SEO_DETAIL 无数据。"
    lines = []
    for r in rows:
        lines.append(" | ".join([
            str(r.get("SECURITY_CODE", "-")),
            str(r.get("SECURITY_NAME_ABBR", "-")),
            _SEO_TYPE_MAP.get(str(r.get("SEO_TYPE", "")), str(r.get("SEO_TYPE", "-") or "-")),
            _wan(r.get("ISSUE_NUM")),
            _price(r.get("ISSUE_PRICE")),
            _yi(r.get("TOTAL_RAISE_FUNDS")),
            _yi(r.get("NET_RAISE_FUNDS")),
            str(r.get("ISSUE_WAY", "-") or "-"),
            _d(r.get("ISSUE_DATE")),
            _d(r.get("ISSUE_LISTING_DATE")),
        ]))
    return "\n".join([
        "# 增发明细",
        "# Source: 东财 datacenter RPT_SEO_DETAIL",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "代码 | 简称 | 类型 | 发行数量(万股) | 发行价(元) | 募资总额(亿) | 募资净额(亿) | 发行方式 | 发行日期 | 上市日期",
        *lines,
    ])


# ---------------------------------------------------------------------------
# 配股
# ---------------------------------------------------------------------------

def get_rights_issue(ticker: str = "", page_size: int = 50) -> str:
    """配股明细（东财 RPT_IPO_ALLOTMENT，按股权登记日降序）。

    Args:
        ticker: 个股代码（6 位）；空则全市场。
        page_size: 返回前 N 条。
    """
    filt = f'(SECURITY_CODE="{ticker.strip()}")' if ticker.strip() else ""
    rows = _dc_get(
        "RPT_IPO_ALLOTMENT",
        filter_str=filt,
        sort_columns="EQUITY_RECORD_DATE",
        sort_types="-1",
        page_size=page_size,
    )
    if not rows:
        scope = ticker or "全市场"
        return f"# 配股明细 | {scope} | 暂无数据\n\n⚠️ 东财 RPT_IPO_ALLOTMENT 无数据。"
    lines = []
    for r in rows:
        lines.append(" | ".join([
            str(r.get("SECURITY_CODE", "-")),
            str(r.get("SECURITY_NAME_ABBR", "-")),
            str(r.get("CORRECODE", "-") or "-"),
            _price(r.get("PLACING_RATIO")),
            _price(r.get("ISSUE_PRICE")),
            _wan(r.get("ISSUE_NUM")),
            _yi(r.get("TOTAL_RAISE_FUNDS")),
            _yi(r.get("NET_RAISE_FUNDS")),
            _d(r.get("EQUITY_RECORD_DATE")),
            _d(r.get("PAY_START_DATE")),
            _d(r.get("PAY_END_DATE")),
            _d(r.get("LISTING_DATE")),
            _d(r.get("EX_DIVIDEND_DATE")),
        ]))
    return "\n".join([
        "# 配股明细",
        "# Source: 东财 datacenter RPT_IPO_ALLOTMENT",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "代码 | 简称 | 配股代码 | 配股比例(每10股) | 配股价(元) | 配股数量(万股) | 募资总额(亿) | 募资净额(亿) | 股权登记日 | 缴款起 | 缴款止 | 上市日 | 除权日",
        *lines,
    ])
