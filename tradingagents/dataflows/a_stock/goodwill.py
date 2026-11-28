"""商誉（Phase 15.01）— 东财数据中心 特色数据·商誉 四表 + 股东大会。

数据源（东财 datacenter-web，2026-09-29 实测核实，全部 code=0）：
reportName 由 data.eastmoney.com/sy/ 页源提取（与 akshare ``stock_sy_em`` 互证）：

* ``RPT_GOODWILL_MARKETSTATISTICS``  A股商誉市场概况  https://data.eastmoney.com/sy/scgk.html
* ``RPT_GOODWILL_INDUSTATISTICS``    行业商誉          https://data.eastmoney.com/sy/hylist.html
* ``RPT_GOODWILL_STOCKDETAILS``      个股商誉明细      https://data.eastmoney.com/sy/list.html
* ``RPT_GOODWILL_STOCKPREDICT``      商誉减值预期明细  https://data.eastmoney.com/sy/yqlist.html

另附：
* ``RPT_GENERALMEETING_DETAIL``      股东大会（公告/召开）  https://data.eastmoney.com/gddh/

已核验字段（2026-06-30 报告期实测）：

* 金额字段（GOODWILL/SUMSHEQUITY/PARENTNETPROFIT/GOODWILL_CHANGE/GOODWILL_PRE/
  PREDICT_NETPROFIT_*）均为 **元**，本模块输出统一换算为 **亿元**（``/1e8``，2 位小数）。
* 比例字段（SUMSHEQUITY_RATIO / PNP_CHANGE_RATIO / PNP_YOY_RATIO /
  PERFORM_CHANGE_*）为 **小数**（0.0216 = 2.16%），本模块输出乘 100 转百分数。
* 市场：``TRADE_BOARD`` ∈ {shzb 沪市主板, kcb 科创板, szzb 深市主板, cyb 创业板}。
* 商誉报表按 ``REPORT_DATE``（报告期）分页；未指定时自动取最新报告期
  （实测 2026-06-30）。市场概况走 ``((GOODWILL_STATE="1")( | IMPAIRMENT_STATE="1"))(TRADE_BOARD="all")``
  过滤，行业/个股/预期走 ``(REPORT_DATE='YYYY-MM-DD')`` 过滤。
"""

from __future__ import annotations

import time
from datetime import datetime, date as _date
from typing import Any

from .http_client import default_client

_DC_WEB = "https://datacenter-web.eastmoney.com/api/data/v1/get"

_MARKET_MAP = {
    "shzb": "沪市主板",
    "kcb": "科创板",
    "szzb": "深市主板",
    "cyb": "创业板",
}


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
        print(f"[goodwill] {report_name} failed: {last_exc}")
    return []


def _norm_date(text: str) -> str:
    """把 ``YYYYMMDD`` / ``YYYY-MM-DD`` 归一为 ``YYYY-MM-DD``；空串原样返回。"""
    t = str(text or "").strip()
    if not t:
        return ""
    if "-" in t:
        return t[:10]
    if len(t) == 8 and t.isdigit():
        return f"{t[:4]}-{t[4:6]}-{t[6:]}"
    return t


def _latest_report_date(report_name: str, fallback: str = "") -> str:
    """取报表最新 ``REPORT_DATE``（无过滤、按报告期降序的首行）。"""
    rows = _dc_get(report_name, sort_columns="REPORT_DATE", sort_types="-1", page_size=1)
    if rows:
        d = str(rows[0].get("REPORT_DATE", ""))[:10]
        if d:
            return d
    return fallback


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


def _pct(v: Any) -> str:
    """小数 → 百分数字符串（2 位小数）；空值 → ``-``。"""
    f = _to_float(v)
    return "-" if f is None else f"{f * 100:.2f}"


def _num2(v: Any) -> str:
    """已是百分数的数值 → 2 位小数字符串（不再 ×100）；空值 → ``-``。"""
    f = _to_float(v)
    return "-" if f is None else f"{f:.2f}"


def _d(v: Any) -> str:
    return str(v)[:10] if v else "-"


# ---------------------------------------------------------------------------
# 商誉市场概况
# ---------------------------------------------------------------------------

def get_goodwill_market(page_size: int = 12) -> str:
    """A股商誉市场概况（东财 RPT_GOODWILL_MARKETSTATISTICS，按报告期降序）。

    Returns:
        Markdown 管道表（供 ``_parse_goodwill_market`` 解析）。
    """
    rows = _dc_get(
        "RPT_GOODWILL_MARKETSTATISTICS",
        filter_str='((GOODWILL_STATE="1")( | IMPAIRMENT_STATE="1"))(TRADE_BOARD="all")',
        sort_columns="REPORT_DATE",
        sort_types="-1",
        page_size=page_size,
    )
    if not rows:
        return (
            "# A股商誉市场概况 | 暂无数据\n\n"
            "⚠️ 东财 RPT_GOODWILL_MARKETSTATISTICS 无数据（接口 9701 繁忙，可稍后重试）。"
        )
    lines = []
    for r in rows:
        lines.append(" | ".join([
            _d(r.get("REPORT_DATE")),
            _yi(r.get("GOODWILL")),
            _yi(r.get("GOODWILL_CHANGE")),
            _yi(r.get("SUMSHEQUITY")),
            _pct(r.get("SUMSHEQUITY_RATIO")),
            _pct(r.get("SUMSHEQUITY_CHANGE_RATIO")),
            _yi(r.get("PARENTNETPROFIT")),
            _pct(r.get("PNP_CHANGE_RATIO")),
        ]))
    return "\n".join([
        "# A股商誉市场概况",
        "# Source: 东财 datacenter RPT_GOODWILL_MARKETSTATISTICS",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "报告期 | 商誉(亿) | 商誉减值(亿) | 净资产(亿) | 商誉占净资产比例% | 商誉减值占净资产比例% | 净利润规模(亿) | 商誉减值占净利润比例%",
        *lines,
    ])


# ---------------------------------------------------------------------------
# 行业商誉
# ---------------------------------------------------------------------------

def get_goodwill_industry(report_date: str = "", page_size: int = 50) -> str:
    """行业商誉（东财 RPT_GOODWILL_INDUSTATISTICS，按商誉占净资产比例降序）。

    Args:
        report_date: 报告期 ``YYYY-MM-DD`` / ``YYYYMMDD``；空则取最新报告期。
        page_size: 返回前 N 个行业。
    """
    rd = _norm_date(report_date) or _latest_report_date("RPT_GOODWILL_INDUSTATISTICS")
    if not rd:
        return "# 行业商誉 | 暂无数据\n\n⚠️ 东财 RPT_GOODWILL_INDUSTATISTICS 无数据。"
    rows = _dc_get(
        "RPT_GOODWILL_INDUSTATISTICS",
        filter_str=f"(REPORT_DATE='{rd}')",
        sort_columns="SUMSHEQUITY_RATIO",
        sort_types="-1",
        page_size=page_size,
    )
    if not rows:
        return f"# 行业商誉 | {rd} | 暂无数据\n\n⚠️ 该报告期无数据。"
    lines = []
    for r in rows:
        lines.append(" | ".join([
            str(r.get("INDUSTRY_NAME", "-")),
            str(r.get("ORG_NUM", "-")),
            _yi(r.get("GOODWILL")),
            _yi(r.get("SUMSHEQUITY")),
            _pct(r.get("SUMSHEQUITY_RATIO")),
            _yi(r.get("PARENTNETPROFIT")),
        ]))
    return "\n".join([
        f"# 行业商誉 | {rd}",
        "# Source: 东财 datacenter RPT_GOODWILL_INDUSTATISTICS",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "行业 | 公司家数 | 商誉(亿) | 净资产(亿) | 商誉占净资产比例% | 净利润(亿)",
        *lines,
    ])


# ---------------------------------------------------------------------------
# 个股商誉明细
# ---------------------------------------------------------------------------

def get_goodwill_stock(report_date: str = "", page_size: int = 50, market: str = "") -> str:
    """个股商誉明细（东财 RPT_GOODWILL_STOCKDETAILS，按商誉规模降序）。

    Args:
        report_date: 报告期；空则取最新。
        page_size: 返回前 N 只个股。
        market: 可选交易板块过滤 ``shzb``/``kcb``/``szzb``/``cyb``（空=全部）。
    """
    rd = _norm_date(report_date) or _latest_report_date("RPT_GOODWILL_STOCKDETAILS")
    if not rd:
        return "# 个股商誉明细 | 暂无数据\n\n⚠️ 东财 RPT_GOODWILL_STOCKDETAILS 无数据。"
    filt = f"(REPORT_DATE='{rd}')"
    if market in _MARKET_MAP:
        filt += f'(TRADE_BOARD="{market}")'
    rows = _dc_get(
        "RPT_GOODWILL_STOCKDETAILS",
        filter_str=filt,
        sort_columns="GOODWILL",
        sort_types="-1",
        page_size=page_size,
    )
    if not rows:
        return f"# 个股商誉明细 | {rd} | 暂无数据\n\n⚠️ 该报告期无数据。"
    lines = []
    for r in rows:
        lines.append(" | ".join([
            str(r.get("SECURITY_CODE", "-")),
            str(r.get("SECURITY_NAME_ABBR", "-")),
            _MARKET_MAP.get(str(r.get("TRADE_BOARD", "")), "-"),
            _yi(r.get("GOODWILL")),
            _yi(r.get("GOODWILL_PRE")),
            _pct(r.get("SUMSHEQUITY_RATIO")),
            _yi(r.get("PARENTNETPROFIT")),
            _pct(r.get("PNP_YOY_RATIO")),
            _d(r.get("NOTICE_DATE")),
        ]))
    return "\n".join([
        f"# 个股商誉明细 | {rd}",
        "# Source: 东财 datacenter RPT_GOODWILL_STOCKDETAILS",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "代码 | 简称 | 市场 | 商誉(亿) | 上年商誉(亿) | 商誉占净资产比例% | 净利润(亿) | 净利润同比% | 公告日期",
        *lines,
    ])


# ---------------------------------------------------------------------------
# 商誉减值预期明细
# ---------------------------------------------------------------------------

def get_goodwill_predict(report_date: str = "", page_size: int = 50) -> str:
    """商誉减值预期明细（东财 RPT_GOODWILL_STOCKPREDICT，按公告日降序）。

    业绩预告含商誉减值迹象者；字段含预计净利润区间与业绩变动幅度。
    """
    rd = _norm_date(report_date) or _latest_report_date("RPT_GOODWILL_STOCKPREDICT")
    if not rd:
        return "# 商誉减值预期明细 | 暂无数据\n\n⚠️ 东财 RPT_GOODWILL_STOCKPREDICT 无数据。"
    rows = _dc_get(
        "RPT_GOODWILL_STOCKPREDICT",
        filter_str=f"(REPORT_DATE='{rd}')",
        sort_columns="NOTICE_DATE,SECURITY_CODE",
        sort_types="-1,-1",
        page_size=page_size,
    )
    if not rows:
        return f"# 商誉减值预期明细 | {rd} | 暂无数据\n\n⚠️ 该报告期无数据。"
    # 同一股票可能因多行业分类重复出现，按代码去重（保留排序后首行）。
    seen: set[str] = set()
    deduped: list[dict] = []
    for r in rows:
        code = str(r.get("SECURITY_CODE", ""))
        if code and code in seen:
            continue
        seen.add(code)
        deduped.append(r)
    lines = []
    for r in deduped:
        lines.append(" | ".join([
            str(r.get("SECURITY_CODE", "-")),
            str(r.get("SECURITY_NAME_ABBR", "-")),
            str(r.get("INDUSTRY_NAME", "-") or "-"),
            str(r.get("PREDICT_TYPE", "-") or "-"),
            _yi(r.get("PREDICT_NETPROFIT_LOWER")),
            _yi(r.get("PREDICT_NETPROFIT_UPPER")),
            _num2(r.get("PERFORM_CHANGE_LOWER")),
            _num2(r.get("PERFORM_CHANGE_UPPER")),
            _yi(r.get("NEWEST_GOODWILL")),
            _d(r.get("NOTICE_DATE")),
        ]))
    return "\n".join([
        f"# 商誉减值预期明细 | {rd}",
        "# Source: 东财 datacenter RPT_GOODWILL_STOCKPREDICT",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "代码 | 简称 | 行业 | 预告类型 | 预计净利润下限(亿) | 预计净利润上限(亿) | 业绩变动下限% | 业绩变动上限% | 最新商誉(亿) | 公告日期",
        *lines,
    ])


# ---------------------------------------------------------------------------
# 股东大会
# ---------------------------------------------------------------------------

def get_shareholder_meeting(
    ticker: str = "",
    curr_date: str = "",
    page_size: int = 50,
    upcoming: bool = False,
) -> str:
    """股东大会（东财 RPT_GENERALMEETING_DETAIL，2026-09-29 实测 70k 页）。

    Args:
        ticker: 个股代码（6 位）；空则全市场。
        curr_date: 参考日期 YYYY-MM-DD；``upcoming`` 时用于筛选股权登记日 ≥ 该日。
        page_size: 返回前 N 条。
        upcoming: True=按股权登记日升序取未来会议；False=按公告日降序取最近公告。
    """
    today = _norm_date(curr_date) or _date.today().isoformat()
    filt = ""
    if ticker:
        filt = f'(SECURITY_CODE="{ticker.strip()}")'
    if upcoming:
        filt += f"(EQUITY_RECORD_DATE>='{today}')"
        sort_cols, sort_types = "EQUITY_RECORD_DATE", "1"
    else:
        sort_cols, sort_types = "NOTICE_DATE", "-1"

    rows = _dc_get(
        "RPT_GENERALMEETING_DETAIL",
        filter_str=filt,
        sort_columns=sort_cols,
        sort_types=sort_types,
        page_size=page_size,
    )
    if not rows:
        scope = ticker or "全市场"
        return f"# 股东大会 | {scope} | 暂无数据\n\n⚠️ 东财 RPT_GENERALMEETING_DETAIL 无数据。"
    lines = []
    for r in rows:
        lines.append(" | ".join([
            str(r.get("SECURITY_CODE", "-")),
            str(r.get("SECURITY_NAME_ABBR", "-")),
            str(r.get("MEETING_TITLE", "-") or "-"),
            str(r.get("GM_TYPE_NAME", "-") or "-"),
            _d(r.get("EQUITY_RECORD_DATE")),
            _d(r.get("ONSITE_RECORD_DATE")),
            _d(r.get("WEB_START_DATE")),
            _d(r.get("WEB_END_DATE")),
            _d(r.get("NOTICE_DATE")),
            str(r.get("GM_STATE_NAME", "-") or "-"),
        ]))
    return "\n".join([
        "# 股东大会",
        "# Source: 东财 datacenter RPT_GENERALMEETING_DETAIL",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "代码 | 简称 | 会议名称 | 类型 | 股权登记日 | 现场会日 | 网络投票起 | 网络投票止 | 公告日期 | 状态",
        *lines,
    ])
