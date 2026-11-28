"""业绩报表（Phase 17.04）— 东财数据中心 财报数据·业绩报表（实际披露业绩）。

数据源（东财 datacenter-web，2026-10-02 实测核实，code=0）：

* ``RPT_LICO_FN_CPD``  业绩报表  https://data.eastmoney.com/bbsj/yjbb/

与既有 ``earnings_forecast``（业绩预告）/ ``earnings_express``（业绩快报）互补，
本表为**实际披露业绩**（每股每报告期一行；600519 实测 103 期）。

已核验字段与量纲（2026-10-02 实测，600519 2026-06-30）：

* 金额字段：``TOTAL_OPERATE_INCOME``（营业总收入）/ ``PARENT_NETPROFIT``
  （归母净利润）为 **元** → 本模块输出 **亿元**（``/1e8``，2 位小数）；
  ``BASIC_EPS`` / ``BPS`` / ``MGJYXJJE``（每股经营现金流）为 **元**（原值）。
* 百分数字段（**已是百分数**，不再 ×100）：``WEIGHTAVG_ROE``（加权 ROE，
  16.75 = 16.75%）/ ``YSTZ``（营收同比）/ ``SJLTZ``（净利同比）/ ``XSMLL``
  （销售毛利率）/ ``YSHZ``（营收环比）/ ``SJLHZ``（净利环比）。
* 个股模式：`(SECURITY_CODE="…")` 按报告期降序（全部历史）；
  市场模式：`(REPORTDATE='YYYY-MM-DD')` 按归母净利润降序（最新报告期，
  缺省自动取报表最新 ``REPORTDATE``）。
* ``ASSIGNDSCRPT`` 为分配预案文本（如「不分配不转增」「10派280.242元」）。
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

from .http_client import default_client

_DC_WEB = "https://datacenter-web.eastmoney.com/api/data/v1/get"

_COLS = (
    "SECURITY_CODE,SECURITY_NAME_ABBR,REPORTDATE,DATATYPE,TOTAL_OPERATE_INCOME,"
    "YSTZ,PARENT_NETPROFIT,SJLTZ,SJLHZ,BASIC_EPS,BPS,WEIGHTAVG_ROE,XSMLL,"
    "MGJYXJJE,ASSIGNDSCRPT,NOTICE_DATE"
)


def _dc_get(
    *,
    filter_str: str = "",
    sort_columns: str = "",
    sort_types: str = "-1",
    page_size: int = 50,
    retries: int = 3,
) -> list[dict]:
    """东财 datacenter-web 单页查询（代理绕过 + 重试，网络异常降级为空）。"""
    params = {
        "reportName": "RPT_LICO_FN_CPD",
        "columns": _COLS,
        "pageNumber": "1",
        "pageSize": str(max(1, page_size)),
        "sortColumns": sort_columns,
        "sortTypes": sort_types,
        "filter": filter_str,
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
        print(f"[earnings_report] RPT_LICO_FN_CPD failed: {last_exc}")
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


def _num2(v: Any) -> str:
    """已是百分数的数值 → 2 位小数字符串（不再 ×100）；空值 → ``-``。"""
    f = _to_float(v)
    return "-" if f is None else f"{f:.2f}"


def _price(v: Any) -> str:
    f = _to_float(v)
    return "-" if f is None else f"{f:.2f}"


def _d(v: Any) -> str:
    return str(v)[:10] if v else "-"


def _clean(v: Any) -> str:
    return str(v) if v not in (None, "") else "-"


def _latest_reportdate() -> str:
    """报表最新报告期（YYYY-MM-DD）。"""
    rows = _dc_get(sort_columns="REPORTDATE", sort_types="-1", page_size=1)
    return str(rows[0].get("REPORTDATE", ""))[:10] if rows else ""


def get_earnings_report(ticker: str = "", report_date: str = "", page_size: int = 50) -> str:
    """业绩报表（东财 RPT_LICO_FN_CPD）。

    Args:
        ticker: 个股代码（6 位）→ 该股全部报告期的实际披露业绩（按报告期降序）；
                空则全市场最新报告期（按归母净利润降序）。
        report_date: 报告期 YYYY-MM-DD；市场模式空则取报表最新报告期。
        page_size: 返回前 N 条。

    Returns:
        Markdown 管道表（供 ``_parse_earnings_report`` 解析）。
    """
    t = str(ticker or "").strip()
    if t:
        rows = _dc_get(
            filter_str=f'(SECURITY_CODE="{t}")',
            sort_columns="REPORTDATE",
            sort_types="-1",
            page_size=page_size,
        )
    else:
        rd = str(report_date or "").strip()[:10] or _latest_reportdate()
        if not rd:
            return "# 业绩报表 | 暂无数据\n\n⚠️ 东财 RPT_LICO_FN_CPD 无数据。"
        rows = _dc_get(
            filter_str=f"(REPORTDATE='{rd}')",
            sort_columns="PARENT_NETPROFIT",
            sort_types="-1",
            page_size=page_size,
        )
    if not rows:
        scope = t or "全市场最新报告期"
        return f"# 业绩报表 | {scope} | 暂无数据\n\n⚠️ 东财 RPT_LICO_FN_CPD 无数据。"
    rd_label = "" if t else f" | {str(rows[0].get('REPORTDATE', ''))[:10]}"
    lines = []
    for r in rows:
        lines.append(" | ".join([
            _clean(r.get("SECURITY_CODE")),
            _clean(r.get("SECURITY_NAME_ABBR")),
            _d(r.get("REPORTDATE")),
            _yi(r.get("TOTAL_OPERATE_INCOME")),
            _num2(r.get("YSTZ")),
            _yi(r.get("PARENT_NETPROFIT")),
            _num2(r.get("SJLTZ")),
            _price(r.get("BASIC_EPS")),
            _price(r.get("BPS")),
            _num2(r.get("WEIGHTAVG_ROE")),
            _num2(r.get("XSMLL")),
            _clean(r.get("ASSIGNDSCRPT")),
            _d(r.get("NOTICE_DATE")),
        ]))
    return "\n".join([
        f"# 业绩报表{rd_label}",
        "# Source: 东财 datacenter RPT_LICO_FN_CPD",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "代码 | 简称 | 报告期 | 营收(亿) | 营收同比% | 净利(亿) | 净利同比% | EPS | BPS | ROE% | 毛利率% | 分配预案 | 公告日",
        *lines,
    ])
