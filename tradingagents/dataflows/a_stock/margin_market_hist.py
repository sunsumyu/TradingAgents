"""融资融券·市场历史（Phase 17.36）— 东财数据中心 rzrq 域市场维度时序。

数据源（东财数据中心·融资融券，2026-11-15 实测核实 code=0；页 JS
``newstatic/js/rzrq/default.js``）：``RPTA_WEB_RZRQ_LSSH``（两融市场历史，8983 行 =
沪 4037 日 + 深 4036 日），列含 ``DIM_DATE,SCDM,XOB_MARKET_0001,RZYE,RZMRE,RZCHE,
RZJME,RQYL,RQYE,RQMCL,RQCHL,RQJMG,RZRQYE,RZYEZB,LTSZ,NEW,ZDF,RZMRE3D/5D/10D,…``。

**与既有 feature 的分工：** ``margin_market_stat``（akshare 交易所口径）为市场两融
时序的既有实现，本 feature 为东财直连口径的**同维度增强版**（同一时序 + 指数联动 +
融资余额占比），口径互补保留，不替换。

**市场码（实测）：** ``SCDM`` ``007``=融资融券_沪证（4037 日）/ ``001``=融资融券_深证
（4036 日）；深证数据滞后一交易日为常态（2026-11-15 查最新沪 11-13 / 深 11-12）。
``market=total`` 走 ``RPTA_RZRQ_LSHJ``（两融历史**合计**，4036 日）——为**全市场（含
北交所）合计**口径：2026-11-12 合计 RZYE 22738.3 亿 ≠ 沪 11779.4 + 深 10883.9 =
22663.3 亿，差值 75 亿即北交所两融（LSSH 无北证单列）。合计表 ``NEW``/``ZDF`` 为
沪深300 收盘/涨跌幅（与 GDSCTJ 同源 11-12 收盘 4043.93 ✓）。

**量纲核验（本工单核心，2026-11-15 数值互证，沪证 2026-11-13）：**

* ``RZYE``（融资余额）/``RZMRE``（融资买入额）/``RZCHE``（融资偿还额）/``RZJME``
  （融资净买入）/``RQYE``（融券余额）/``RZRQYE``（两融余额）单位**元**——恒等式
  ``RZJME = RZMRE − RZCHE``（73820243959 − 82492029916 = −8671785957 ✓）、
  ``RZRQYE = RZYE + RQYE``（1169263907994 + 18956484180 = 1188220392174 ✓）。
* ``RQYL``（融券余量）/``RQMCL``（融券卖出量）/``RQCHL``（融券偿还量）/``RQJMG``
  （融券净卖出量）单位**股**——恒等式 ``RQJMG = RQMCL − RQCHL``
  （131775250 − 57399332 = 74375918 ✓）。
* ``RZYEZB``（融资余额占流通市值比）**已是百分数**：1169263907994 ÷ 57290290000000
  × 100 = 2.041 = RZYEZB ✓（分母 ``LTSZ`` 流通市值，单位元，量级 57.29 万亿 ✓）。
* ``NEW``（沪深300? 否——对应市场指数收盘，沪证 3634.35）/``ZDF``（指数涨跌幅）
  **已是百分数**（-0.587 = -0.59%）。

**不暴露字段（严守「不确定不擅自改」）：** ``RZMRE3D/5D/10D``、``RZCHE3D/5D/10D``、
``RZJME3D/5D/10D``、``RQMCL3D/5D/10D``、``RQCHL3D/5D/10D``、``RQJMG3D/5D/10D``、
``ZDF3D/5D/10D``（3/5/10 日聚合，本 feature 为逐日时序）；``LTSZ``（流通市值，
已由占比字段蕴含）；``SCDM``/``XOB_MARKET_0001``（市场码/中文市场名，与参数重复）→
不暴露。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
_REPORT = "RPTA_WEB_RZRQ_LSSH"
_REPORT_TOTAL = "RPTA_RZRQ_LSHJ"

_MARKETS = {"sh": "007", "sz": "001"}

_HEADER = (
    "日期 | 融资余额(元) | 融资买入额(元) | 融资偿还额(元) | 融资净买入(元) | "
    "融券余量(股) | 融券余额(元) | 融券卖出量(股) | 两融余额(元) | 融资余额占比(%) | "
    "指数收盘 | 指数涨跌幅(%)"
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


def get_margin_market_hist(market: str = "sh", limit: int = 60) -> str:
    """融资融券市场历史（东财 RPTA_WEB_RZRQ_LSSH / RPTA_RZRQ_LSHJ，按日期降序）。

    Args:
        market: ``sh`` 沪证 / ``sz`` 深证 / ``total`` 全市场含北交所合计
            （缺省 sh；深证数据滞后一交易日为常态）。
        limit: 最多返回交易日数（缺省 60）。
    """
    mkt = str(market or "sh").strip().lower()
    if mkt == "total":
        scdm = "total"
        label = "全市场合计"
        report = _REPORT_TOTAL
        date_filter = ""
    else:
        scdm = _MARKETS.get(mkt, _MARKETS["sh"])
        label = "沪证" if scdm == "007" else "深证"
        report = _REPORT
        date_filter = f'(SCDM="{scdm}")'
    title = f"# 融资融券市场历史 | {label}"
    cap = max(1, int(limit))
    try:
        r = default_client.get(
            _URL,
            params={
                "reportName": report,
                "columns": "ALL",
                "filter": date_filter,
                "pageNumber": 1,
                "pageSize": min(500, cap),
                "sortColumns": "DIM_DATE",
                "sortTypes": "-1",
                "source": "WEB",
                "client": "WEB",
            },
            timeout=25,
        )
        rows = ((r.json().get("result") or {}).get("data")) or []
    except Exception as exc:  # noqa: BLE001
        logger.warning("margin market hist failed: %s", exc)
        return "\n".join(_head(title, "融资融券市场历史") + ["⚠️ 融资融券市场历史接口不可用。"])

    lines = _head(title, "融资融券市场历史")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_HEADER)
    for r0 in rows[:cap]:
        lines.append(" | ".join([
            _d10(r0.get("DIM_DATE")),
            _f(r0.get("RZYE")),       # 元
            _f(r0.get("RZMRE")),      # 元
            _f(r0.get("RZCHE")),      # 元
            _f(r0.get("RZJME")),      # 元，带符号
            _i(r0.get("RQYL")),       # 股
            _f(r0.get("RQYE")),       # 元
            _i(r0.get("RQMCL")),      # 股
            _f(r0.get("RZRQYE")),     # 元
            _f(r0.get("RZYEZB")),     # 已是百分数
            _f(r0.get("NEW")),        # 指数收盘
            _f(r0.get("ZDF")),        # 已是百分数
        ]))
    return "\n".join(lines)
