"""转融通（Phase 16.04）— 中证金融 转融资/转融券（个股出借明细 + 月度统计 + 费率）。

数据源（东财 datacenter-web，2026-10-01 实测核实，全部 code=0）：
reportName 提取自 data.eastmoney.com/zrt/（转融通）页外链 JS：

* ``RPT_REFINANCE_TRAN_DEL``       个股转融券出借明细（2285916 条，**冻结历史**）
* ``RPT_MONTHLY_STATISTICS``       转融通月度市场统计（169 条，滚动更新）
* ``RPT_REFINANCE_ANNUALIZED_RATE`` 转融资费率曲线（3419 条，日频更新）

**关键事实：转融券业务已于 2024-09-30 终止**（证监会 2024-07 暂停、9 月底了结），
出借明细表最后一行为 2024-09-30，属历史数据；转融资（券商向中证金融融资）仍在运行，
月度统计最新到 2026-08。

已核验字段与量纲（2026-10-01 实测）：

* 数量字段（``BEG_BALANCE_NUM``/``END_BALANCE_NUM``）为 **万股**；
  余额字段（``END_BALANCE``）为 **万元** —— 交叉验证：600519 2024-09-25
  6.2 万股 × 1399 元/股 = 8673.8 万元，与 ``END_BALANCE`` 完全吻合。
* ``CHANGE_RATE``（涨跌幅）**已是百分数**（10.03 = 10.03%）。
* 费率字段（``MARGIN_FIN_YEARIROUT3/7/14/28/182``）为**小数**（0.035 = 3.5%），
  本模块 ×100 输出。
* 月度统计 ``MARGIN_TRADE_AMT``/``MFL_BALANCE`` 等（亿）为**亿元**原值；
  ``AVG_DEPOSIT_RATIO``/``LOW_DEPOSIT_RATIO``（保证金比例）**已是百分数**。
* 个股明细 ``(SECURITY_CODE="…")`` 按交易日降序（无个股过滤时最新行为 2024-09-30，
  全市场视图无意义，故个股必填）。
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

from .http_client import default_client

_DC_WEB = "https://datacenter-web.eastmoney.com/api/data/v1/get"

_DETAIL_COLS = (
    "SECURITY_CODE,SECURITY_NAME_ABBR,TRADE_DATE,BEG_BALANCE_NUM,END_BALANCE_NUM,"
    "END_BALANCE,CLOSE_PRICE,CHANGE_RATE"
)
_MONTHLY_COLS = (
    "TRADE_MONTH,TOTAL_MFL_TRADEAMT,MFL_RETURN_ATM,MFL_BALANCE,MSL_BALANCE,"
    "TOTAL_DEPOSIT,AVG_DEPOSIT_RATIO,LOW_DEPOSIT_RATIO,STOCK_INDEX_SH"
)
_RATE_COLS = (
    "TRADE_DATE,MARGIN_FIN_YEARIROUT3,MARGIN_FIN_YEARIROUT7,MARGIN_FIN_YEARIROUT14,"
    "MARGIN_FIN_YEARIROUT28,MARGIN_FIN_YEARIROUT182"
)


def _dc_get(
    report_name: str,
    columns: str,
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
        "columns": columns,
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
        print(f"[securities_lending] {report_name} failed: {last_exc}")
    return []


def _to_float(v: Any) -> float | None:
    try:
        if v is None or v == "":
            return None
        return float(v)
    except (TypeError, ValueError):
        return None


def _wan_share(v: Any) -> str:
    """万股数值 → 2 位小数字符串；空值 → ``-``。"""
    f = _to_float(v)
    return "-" if f is None else f"{f:.2f}"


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


def _clean(v: Any) -> str:
    return str(v) if v not in (None, "") else "-"


# ---------------------------------------------------------------------------
# 个股转融券出借明细（冻结历史，2024-09-30 止）
# ---------------------------------------------------------------------------

def get_lending_detail(ticker: str, page_size: int = 50) -> str:
    """个股转融券出借明细（东财 RPT_REFINANCE_TRAN_DEL，按交易日降序）。

    Args:
        ticker: 个股代码（6 位，必填——该表为冻结历史，全市场视图无意义）。
        page_size: 返回前 N 条。

    Returns:
        Markdown 管道表（供 ``_parse_lending_detail`` 解析）。
    """
    t = str(ticker or "").strip()
    if not t:
        return "# 转融通出借明细 | 暂无数据\n\n⚠️ 需指定个股代码。"
    rows = _dc_get(
        "RPT_REFINANCE_TRAN_DEL",
        _DETAIL_COLS,
        filter_str=f'(SECURITY_CODE="{t}")',
        sort_columns="TRADE_DATE",
        sort_types="-1",
        page_size=page_size,
    )
    if not rows:
        return f"# 转融通出借明细 | {t} | 暂无数据\n\n⚠️ 东财 RPT_REFINANCE_TRAN_DEL 无数据（转融券业务 2024-09-30 终止，此前无出借记录的个股为空）。"
    lines = []
    for r in rows:
        lines.append(" | ".join([
            _clean(r.get("SECURITY_CODE")),
            _clean(r.get("SECURITY_NAME_ABBR")),
            _d(r.get("TRADE_DATE")),
            _wan_share(r.get("BEG_BALANCE_NUM")),
            _wan_share(r.get("END_BALANCE_NUM")),
            _wan_share(r.get("END_BALANCE")),
            _num2(r.get("CLOSE_PRICE")),
            _num2(r.get("CHANGE_RATE")),
        ]))
    return "\n".join([
        "# 转融通出借明细",
        "# Source: 东财 datacenter RPT_REFINANCE_TRAN_DEL（转融券业务 2024-09-30 终止，历史数据）",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "代码 | 简称 | 交易日期 | 期初出借(万股) | 期末出借(万股) | 出借余额(万元) | 收盘价 | 涨跌幅%",
        *lines,
    ])


# ---------------------------------------------------------------------------
# 转融通月度统计（滚动更新）
# ---------------------------------------------------------------------------

def get_lending_monthly(page_size: int = 12) -> str:
    """转融通月度市场统计（东财 RPT_MONTHLY_STATISTICS，按月份降序）。

    Returns:
        Markdown 管道表（供 ``_parse_lending_monthly`` 解析）。
    """
    rows = _dc_get(
        "RPT_MONTHLY_STATISTICS",
        _MONTHLY_COLS,
        sort_columns="TRADE_MONTH",
        sort_types="-1",
        page_size=page_size,
    )
    if not rows:
        return "# 转融通月度统计 | 暂无数据\n\n⚠️ 东财 RPT_MONTHLY_STATISTICS 无数据。"
    lines = []
    for r in rows:
        lines.append(" | ".join([
            _clean(r.get("TRADE_MONTH")),
            _wan_share(r.get("TOTAL_MFL_TRADEAMT")),
            _wan_share(r.get("MFL_RETURN_ATM")),
            _wan_share(r.get("MFL_BALANCE")),
            _wan_share(r.get("MSL_BALANCE")),
            _wan_share(r.get("TOTAL_DEPOSIT")),
            _num2(r.get("AVG_DEPOSIT_RATIO")),
            _num2(r.get("LOW_DEPOSIT_RATIO")),
            _num2(r.get("STOCK_INDEX_SH")),
        ]))
    return "\n".join([
        "# 转融通月度统计",
        "# Source: 东财 datacenter RPT_MONTHLY_STATISTICS",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "月份 | 转融资成交(亿) | 转融资偿还(亿) | 转融资余额(亿) | 转融券余额(亿) | 总保证金(亿) | 平均保证金比例% | 最低保证金比例% | 上证指数",
        *lines,
    ])


# ---------------------------------------------------------------------------
# 转融资费率曲线（日频）
# ---------------------------------------------------------------------------

def get_lending_rate(page_size: int = 20) -> str:
    """转融资费率曲线（东财 RPT_REFINANCE_ANNUALIZED_RATE，按交易日降序）。

    Returns:
        Markdown 管道表（供 ``_parse_lending_rate`` 解析）。
    """
    rows = _dc_get(
        "RPT_REFINANCE_ANNUALIZED_RATE",
        _RATE_COLS,
        sort_columns="TRADE_DATE",
        sort_types="-1",
        page_size=page_size,
    )
    if not rows:
        return "# 转融资费率 | 暂无数据\n\n⚠️ 东财 RPT_REFINANCE_ANNUALIZED_RATE 无数据。"
    lines = []
    for r in rows:
        lines.append(" | ".join([
            _d(r.get("TRADE_DATE")),
            _pct(r.get("MARGIN_FIN_YEARIROUT3")),
            _pct(r.get("MARGIN_FIN_YEARIROUT7")),
            _pct(r.get("MARGIN_FIN_YEARIROUT14")),
            _pct(r.get("MARGIN_FIN_YEARIROUT28")),
            _pct(r.get("MARGIN_FIN_YEARIROUT182")),
        ]))
    return "\n".join([
        "# 转融资费率",
        "# Source: 东财 datacenter RPT_REFINANCE_ANNUALIZED_RATE",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "日期 | 3天% | 7天% | 14天% | 28天% | 182天%",
        *lines,
    ])
