"""融资融券·板块区间明细（Phase 17.35）— 东财数据中心 rzrq 域区间口径。

数据源（东财数据中心·融资融券，2026-11-14 实测核实 code=0；页 JS
``newstatic/js/rzrq/default.js``）：``RPTA_WEB_BKQJYMXN``（板块区间交易明细，
2844 行 = 3日/5日/10日 × 行业 127 + 概念 553 + 地域 31），列
``BOARD_CODE,BOARD_NAME,BOARD_TYPE,BOARD_TYPE_CODE,END_DATE,FIN_BALANCE,
MARGIN_BALANCE,FIN_BALANCE_DIFF,LOAN_NETSELL_AMT,LOAN_BALANCE,
NOTLIMITED_MARKETCAP_A,FIN_BALANCE_RATIO,INTERVAL_TYPE,FIN_BUY_AMT,
FIN_REPAY_AMT,LOAN_BALANCE_VOL,FIN_NETSELL_AMT,LOAN_SELL_VOL,LOAN_REPAY_VOL,
LOAN_SELL_AMT,FIN_NETBUY_AMT``。

**与既有 feature 的分工：** ``margin_industry``（``RPTA_WEB_BKJYMXN``，Phase 15.03 收口）
为**当日**口径板块融资融券余额分布；``margin_detail``/``margin_market_stat`` 为个股明细/
市场汇总。本 feature 补齐 **区间口径**（3/5/10 日融资买卖与净额），板块维度与当日口径
互补不重叠。

**区间/板块枚举（实测 count）：** ``INTERVAL_TYPE`` ``3日``/``5日``/``10日``；
``BOARD_TYPE`` ``财富通行业``（127）/``财富通概念``（553）/``财富通地域``（31）——与
``margin_industry`` 同款板块体系。

**量纲核验（本工单核心，2026-11-14 数值互证）：**

* 金额字段单位**元**（与 ``margin_industry`` 同口径输出元）：恒等式
  ``FIN_NETBUY_AMT = FIN_BUY_AMT − FIN_REPAY_AMT`` 实测成立（半导体 5 日：
  87323713828 − 85922342031 = 1401371797 ✓）。
* ``MARGIN_BALANCE（两融余额）= FIN_BALANCE（融资余额）+ LOAN_BALANCE（融券余额）``
  实测成立（159422468847 + 1056643961.86 = 160479112808.86 ✓）。
* ``FIN_BALANCE_RATIO``（融资余额占自由流通市值比）**已是百分数**：
  159422468847 ÷ 5070630166875 × 100 = 3.14 = FIN_BALANCE_RATIO ✓（分母
  ``NOTLIMITED_MARKETCAP_A`` 单位元）。
* ``LOAN_*_VOL``（融券卖出/偿还量）单位**股**；``LOAN_NETSELL_AMT`` 单位元
  （≈ 净卖出量 × 板块内均价，量级自洽）。

**不暴露字段（严守「不确定不擅自改」）：** ``FIN_BALANCE_DIFF``（实测 1594.2 亿 vs
1583.7 亿，疑为期初/前值余额但语义未核实）→ 不暴露；``BOARD_CODE``/``BOARD_TYPE_CODE``
（内部编码）；``FIN_NETSELL_AMT``（融资侧净卖出额，与净买入互为相反数冗余）→ 不暴露。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
_REPORT = "RPTA_WEB_BKQJYMXN"

_INTERVALS = ("3日", "5日", "10日")
_BOARDS = {"行业": "财富通行业", "概念": "财富通概念", "地域": "财富通地域"}

_HEADER = (
    "板块名称 | 融资余额(元) | 融资余额占比(%) | 区间融资买入(元) | 区间融资偿还(元) | "
    "区间融资净买入(元) | 两融余额(元) | 融券余额(元) | 融券余量(股) | 区间融券净卖出(元)"
)


def _num(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        return float(v)
    except (ValueError, TypeError):
        return None


def _f(v, dp: int = 2) -> str:
    n = _num(v)
    if n is None:
        return "-"
    return f"{n:.{dp}f}"


def _i(v) -> str:
    n = _num(v)
    if n is None:
        return "-"
    return f"{int(n)}"


def _d10(v) -> str:
    s = str(v or "").strip()
    return s[:10] if s else "-"


def _head(title: str, source: str) -> list[str]:
    return [
        title,
        f"# Source: 东财 datacenter ({source})",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]


def get_margin_board_interval(
    interval_type: str = "3日", board_type: str = "行业", limit: int = 100
) -> str:
    """板块融资融券区间明细（东财 RPTA_WEB_BKQJYMXN，按融资余额降序）。

    Args:
        interval_type: ``3日`` / ``5日`` / ``10日``（缺省 3日）。
        board_type: ``行业`` / ``概念`` / ``地域``（缺省 行业，映射财富通板块体系）。
        limit: 最多返回行数（缺省 100，按融资余额降序）。
    """
    itv = str(interval_type or "3日").strip()
    if itv not in _INTERVALS:
        itv = "3日"
    bt_key = str(board_type or "行业").strip()
    bt = _BOARDS.get(bt_key, _BOARDS["行业"])
    cap = max(1, int(limit))
    end_date = ""
    try:
        r = default_client.get(
            _URL,
            params={
                "reportName": _REPORT,
                "columns": "ALL",
                "filter": f'(INTERVAL_TYPE="{itv}")(BOARD_TYPE="{bt}")',
                "pageNumber": 1,
                "pageSize": min(500, cap),
                "sortColumns": "FIN_BALANCE",
                "sortTypes": "-1",
                "source": "WEB",
                "client": "WEB",
            },
            timeout=25,
        )
        rows = ((r.json().get("result") or {}).get("data")) or []
        if rows:
            end_date = _d10(rows[0].get("END_DATE"))
    except Exception as exc:  # noqa: BLE001
        logger.warning("margin board interval failed: %s", exc)
        rows = []

    title = f"# 融资融券板块区间 | {end_date or '暂无数据'} | {bt_key} | {itv}"
    lines = _head(title, "融资融券板块区间")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_HEADER)
    for r0 in rows[:cap]:
        lines.append(" | ".join([
            str(r0.get("BOARD_NAME") or "-"),
            _f(r0.get("FIN_BALANCE")),          # 元
            _f(r0.get("FIN_BALANCE_RATIO")),    # 已是百分数
            _f(r0.get("FIN_BUY_AMT")),          # 元
            _f(r0.get("FIN_REPAY_AMT")),
            _f(r0.get("FIN_NETBUY_AMT")),       # 带符号
            _f(r0.get("MARGIN_BALANCE")),       # 元
            _f(r0.get("LOAN_BALANCE")),         # 元
            _i(r0.get("LOAN_BALANCE_VOL")),     # 股
            _f(r0.get("LOAN_NETSELL_AMT")),     # 元，带符号
        ]))
    return "\n".join(lines)
