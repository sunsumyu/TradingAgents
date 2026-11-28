"""个股融资融券历史（Phase 17.34）— 东财数据中心 rzrq 域个股维度时序。

数据源（东财数据中心·融资融券，2026-11-14 实测核实 code=0；页 JS
``newstatic/js/rzrq/default.js``）：``RPTA_WEB_RZRQ_GGMX``（个股两融明细，
6996298 行全市场全历史），列含 ``DATE,MARKET,SCODE,SECNAME,RZYE,RQYL,RZRQYE,
RQYE,RQMCL,RZRQYECZ,RZMRE,SZ,RZYEZB,RZMRE3D,…,RZCHE,…,RZJME,…,RQCHL,…,
RQJMG,…,SPJ,ZDF,RCHANGE3DCP,…,FIN_BALANCE_GR,SECUCODE``。

**与既有 feature 的分工：** ``margin_detail``（akshare，市场/日期维度单日全市场明细）、
``margin_market_stat``（市场汇总时序）、``margin_industry``（板块当日分布）之后，本
feature 补齐 **个股维度两融历史时序**（单股逐日融资/融券余额与买卖），口径互补不重叠。

**量纲核验（本工单核心，2026-11-14 数值互证，贵州茅台 600519）：**

* ``RZYE``（融资余额）/``RZMRE``（融资买入额）/``RZCHE``（融资偿还额）/``RZJME``
  （融资净买入）/``RQYE``（融券余额）/``RZRQYE``（两融余额）单位**元**——
  恒等式 ``RZJME = RZMRE − RZCHE`` 实测成立（2026-11-13：363428328 − 519622701 =
  −156194373 ✓）；``RQYL``（融券余量）/``RQMCL``（融券卖出量）/``RQCHL``（融券偿还量）/
  ``RQJMG``（融券净卖出）单位**股**——``RQYL × SPJ ≈ RQYE`` 互证（221350 股 ×
  1435.26 元 ≈ 317694801 元 ✓）。
* ``RZYEZB``（融资余额占比）**已是百分数**（15058351439 ÷ 1794192118651 × 100 =
  0.839 = RZYEZB ✓，分母为总市值 ``SZ``）。
* ``SPJ`` 收盘价单位**元**（1435.26 与当日行情一致）；``ZDF`` 涨跌幅**已是百分数**
  （1.772 = +1.77%）。
* 恒等式 ``RZRQYE = RZYE + RQYE`` 实测成立（15058351439 + 317694801 =
  15376046240 ✓）。

**不暴露字段（严守「不确定不擅自改」）：** ``FIN_BALANCE_GR``（融资余额日环比增长率，
语义可推导但页面未展示）、``RCHANGE3D/5D/10DCP``（区间涨跌幅，可由 K 线派生）、
``RZMRE3D/5D/10D``、``RZCHE3D/5D/10D``、``RZJME3D/5D/10D``、``RQMCL3D/5D/10D``、
``RQCHL3D/5D/10D``、``RQJMG3D/5D/10D``（3/5/10 日聚合，本 feature 为逐日时序）、
``SZ``（总市值，与行情重复）、``MARKET``（市场中文文本，与代码前缀重复）、
``KCB``/``TRADE_MARKET_CODE``/``TRADE_MARKET``/``SECUCODE``（内部/冗余）→ 不暴露。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
_REPORT = "RPTA_WEB_RZRQ_GGMX"

_HEADER = (
    "日期 | 融资余额(元) | 融资买入额(元) | 融资偿还额(元) | 融资净买入(元) | "
    "融券余量(股) | 融券余额(元) | 融券卖出量(股) | 融券净卖出(股) | "
    "两融余额(元) | 融资余额占比(%) | 收盘价(元) | 涨跌幅(%)"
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


def get_margin_stock_hist(ticker: str, limit: int = 60) -> str:
    """个股融资融券历史（东财 RPTA_WEB_RZRQ_GGMX，按日期降序）。

    Args:
        ticker: 6 位证券代码（必填；市场哨兵/非 A 股代码返回警示）。
        limit: 最多返回交易日数（缺省 60，按日期降序）。
    """
    code = str(ticker or "").strip().split(".")[0]
    title = f"# 个股融资融券历史 | {code}"
    if not (code.isdigit() and len(code) == 6):
        return "\n".join(_head(title, "个股融资融券历史") + ["⚠️ 需要有效的 6 位证券代码。"])
    cap = max(1, int(limit))
    try:
        r = default_client.get(
            _URL,
            params={
                "reportName": _REPORT,
                "columns": "ALL",
                "filter": f'(SCODE="{code}")',
                "pageNumber": 1,
                "pageSize": min(500, cap),
                "sortColumns": "DATE",
                "sortTypes": "-1",
                "source": "WEB",
                "client": "WEB",
            },
            timeout=25,
        )
        rows = ((r.json().get("result") or {}).get("data")) or []
    except Exception as exc:  # noqa: BLE001
        logger.warning("margin stock hist failed: %s", exc)
        return "\n".join(_head(title, "个股融资融券历史") + ["⚠️ 个股两融历史接口不可用。"])

    lines = _head(title, "个股融资融券历史")
    if not rows:
        lines.append("⚠️ 无数据（该股可能无融资融券标的资格）。")
        return "\n".join(lines)
    lines.append(_HEADER)
    for r0 in rows[:cap]:
        lines.append(" | ".join([
            _d10(r0.get("DATE")),
            _f(r0.get("RZYE")),        # 元
            _f(r0.get("RZMRE")),       # 元
            _f(r0.get("RZCHE")),       # 元
            _f(r0.get("RZJME")),       # 元，带符号
            _i(r0.get("RQYL")),        # 股
            _f(r0.get("RQYE")),        # 元
            _i(r0.get("RQMCL")),       # 股
            _i(r0.get("RQJMG")),       # 股，带符号
            _f(r0.get("RZRQYE")),      # 元
            _f(r0.get("RZYEZB")),      # 已是百分数
            _f(r0.get("SPJ")),         # 元
            _f(r0.get("ZDF")),         # 已是百分数
        ]))
    return "\n".join(lines)
