"""股东户数排行 / 筹码集中度（Phase 17.17）— 东财数据中心 gdhs 域。

数据源（东财数据中心·股东户数，2026-10-02 实测核实 code=0）：

* 页面 ``https://data.eastmoney.com/gdhs/``（页 JS ``gdhs/default.js``），市场级
  「股东户数排行（筹码集中度）」由 ``reportName=RPT_HOLDERNUMLATEST`` 提供（每股仅含
  **最新披露期** 一行，5568 行）；报告期下拉由 ``RPT_HOLDERNUM_DATE``（``REPORT_SHOW,
  REPORT_DATE``，如 ``2026中报``→``2026-06-30``）提供。
  注意：本表与个股侧 ``holder_structure.py`` 的 ``RPT_HOLDERNUM_DET``（历史各期）分工——
  排行榜要的是**横截面最新快照**，故用 ``RPT_HOLDERNUMLATEST``（个股历史明细仍走
  ``RPT_HOLDERNUM_DET``，两表口径不同、互不替代）。

**量纲核验（本工单核心，2026-10-02 数值互证）：**

* ``AVG_MARKET_CAP × HOLDER_NUM = TOTAL_MARKET_CAP`` **逐位一致**（贵州茅台
  ``4999794.99996454 × 296404 = 1481959237169.49`` ✓；平安银行 ✓；宁德时代 ✓）→
  ``AVG_MARKET_CAP`` 单位**元**、``TOTAL_MARKET_CAP`` 单位**元**（页表头「户均持股市值(万)」
  「总市值(亿)」即 ÷1e4 / ÷1e8 展示）。
* ``AVG_HOLD_NUM × HOLDER_NUM = TOTAL_A_SHARES`` **逐位一致**（贵州茅台
  ``4217.49234490762 × 296404 = 1250081601`` ✓）→ ``AVG_HOLD_NUM`` 单位**股**、
  ``TOTAL_A_SHARES`` 单位**股**（页表头「户均持股数量(万)」「总股本(亿)」）。
* ``HOLDER_NUM_RATIO``（增减比例）**已是百分数**：贵州茅台 ``(296404−243159)÷243159×100
  = 21.897`` = 原值 ✓（无 ÷100）。
* ``INTERVAL_CHRATE``（区间涨跌幅）**已是百分数**；``CLOSE_PRICE`` 单位**元**（quote f2 同源）。
* ``HOLDER_NUM``/``PRE_HOLDER_NUM``/``HOLDER_NUM_CHANGE`` 为**户数**（整数）。

**排序口径（页 JS filteroptions + 实测）：**

* ``concentrate``（筹码集中，缺省）：``(HOLDER_NUM_RATIO<0)`` 过滤 + ``HOLDER_NUM_RATIO``
  升序——户数**降幅最大**（不带过滤时升序会把 ``RATIO=NULL``（无上期数据）的股票排最前，
  故显式过滤负值，语义即「户数减少」）。
* ``disperse``（筹码分散）：``HOLDER_NUM_RATIO`` 降序（NULL 自动沉底）。
* ``most``（户数最多）：``HOLDER_NUM`` 降序。

**不暴露字段（严守「不确定不擅自改」）：** ``CHANGE_SHARES``/``CHANGE_REASON``（股本变动，
页内详情列、语义未核实）、``PRE_E_DATE``（展示辅助 ``09/03`` 短格式）、``HOLD_N_DATE``、
``SECUCODE``/``TRADE_MARKET_CODE``/``ORG_CODE``/``SECURITY_TYPE_CODE``（技术/冗余）、
``SOURCE``/``IS_MAX_REPORT``/``EUTIME`` → 不暴露。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
_LATEST = "RPT_HOLDERNUMLATEST"

# 排序口径：key → (filter 片段, sortColumns, sortTypes, 显示名)
_ORDERS: dict[str, tuple[str, str, str, str]] = {
    "concentrate": ("(HOLDER_NUM_RATIO<0)", "HOLDER_NUM_RATIO", "1", "筹码集中"),
    "disperse": ("", "HOLDER_NUM_RATIO", "-1", "筹码分散"),
    "most": ("", "HOLDER_NUM", "-1", "户数最多"),
}
_DEFAULT_ORDER = "concentrate"

_HEADER = (
    "代码 | 简称 | 股东户数(户) | 上期户数(户) | 户数增减(户) | 增减比例(%) | 区间涨跌幅(%) | "
    "户均持股市值(万元) | 户均持股数量(万股) | 总市值(亿元) | 总股本(亿股) | 统计截止日 | 公告日期"
)


def _d10(v) -> str:
    s = str(v or "").strip()
    return s[:10] if s else "-"


def _num(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        return float(v)
    except (ValueError, TypeError):
        return None


def _f(v, scale: float = 1.0, dp: int = 2) -> str:
    n = _num(v)
    if n is None:
        return "-"
    return f"{n * scale:.{dp}f}"


def _i(v) -> str:
    n = _num(v)
    return str(int(n)) if n is not None else "-"


def _txt(v) -> str:
    t = str(v).strip() if v not in (None, "") else ""
    return t or "-"


def _fetch(
    report: str,
    *,
    filter_str: str,
    columns: str,
    sort_col: str,
    sort_type: str,
    cap: int,
) -> list[dict]:
    """自动翻页拉取（服务端 500/页上限），最多 ``cap`` 行。"""
    rows: list[dict] = []
    per_page = min(500, max(1, cap))
    page = 1
    while len(rows) < cap:
        params = {
            "reportName": report,
            "columns": columns,
            "filter": filter_str,
            "pageNumber": page,
            "pageSize": per_page,
            "sortColumns": sort_col,
            "sortTypes": sort_type,
            "source": "WEB",
            "client": "WEB",
        }
        r = default_client.get(_URL, params=params, timeout=25)
        batch = ((r.json().get("result") or {}).get("data")) or []
        if not batch:
            break
        rows.extend(batch)
        if len(batch) < per_page:
            break
        page += 1
    return rows[:cap]


def _head(title: str, source: str) -> list[str]:
    return [
        title,
        f"# Source: 东财 datacenter ({source})",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]


def get_holder_num_rank(
    order: str = "concentrate", report_date: str = "", page_size: int = 100
) -> str:
    """股东户数排行（东财 RPT_HOLDERNUMLATEST，市场级最新快照）。

    对应东财「数据中心 → 股东户数」筹码集中度排行。

    Args:
        order: concentrate（筹码集中：户数降幅最大，缺省）/ disperse（筹码分散：
            户数增幅最大）/ most（户数最多）。
        report_date: 报告期 ``YYYY-MM-DD``（``END_DATE`` 过滤，即「该股最新披露期=此期」）；
            空 → 最新（不筛选，取每股最新披露期）。
        page_size: 最多返回股票数（默认 100）。
    """
    key = str(order or "").strip() or _DEFAULT_ORDER
    flt, sort_col, sort_type, name = _ORDERS.get(key, _ORDERS[_DEFAULT_ORDER])
    title = f"# 股东户数排行 | {name}"
    rd = str(report_date or "").strip()
    filter_str = flt
    if rd:
        filter_str = f"{filter_str}(END_DATE='{rd}')" if filter_str else f"(END_DATE='{rd}')"
    cap = max(1, int(page_size))
    try:
        rows = _fetch(
            _LATEST,
            filter_str=filter_str,
            columns="ALL",
            sort_col=sort_col,
            sort_type=sort_type,
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("holder num rank failed for %s: %s", key, exc)
        return "\n".join(_head(title, "股东户数") + ["⚠️ 股东户数排行接口不可用。"])

    if rd:
        title = f"{title} | {rd}"
    lines = _head(title, "股东户数")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _txt(r.get("SECURITY_CODE")),
            _txt(r.get("SECURITY_NAME_ABBR")),
            _i(r.get("HOLDER_NUM")),
            _i(r.get("PRE_HOLDER_NUM")),
            _i(r.get("HOLDER_NUM_CHANGE")),
            _f(r.get("HOLDER_NUM_RATIO")),      # 已是百分数
            _f(r.get("INTERVAL_CHRATE")),       # 已是百分数
            _f(r.get("AVG_MARKET_CAP"), 1e-4),  # 元 → 万元
            _f(r.get("AVG_HOLD_NUM"), 1e-4),    # 股 → 万股
            _f(r.get("TOTAL_MARKET_CAP"), 1e-8),  # 元 → 亿元
            _f(r.get("TOTAL_A_SHARES"), 1e-8),    # 股 → 亿股
            _d10(r.get("END_DATE")),
            _d10(r.get("HOLD_NOTICE_DATE")),
        ]))
    return "\n".join(lines)
