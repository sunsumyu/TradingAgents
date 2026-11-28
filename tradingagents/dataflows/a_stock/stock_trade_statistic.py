"""全国股票交易统计（Phase 17.35）— 东财数据中心 cjsj 域。

数据源（东财数据中心·经济数据，2026-11-14 实测核实 code=0；页
``https://data.eastmoney.com/cjsj/gpjytj.html``，页 JS ``newstatic/js/cjsj/gpjytj.js``
——页内注释「全国股票交易统计表」，为 echarts 图表页无表格列标签）：
``RPT_ECONOMY_STOCK_STATISTICS``（沪深两市**月度**成交概况，227 月），列
``REPORT_DATE,TIME,TOTAL_SHARES_SH,TOTAL_MARKE_SH,DEAL_AMOUNT_SH,VOLUME_SH,
HIGH_INDEX_SH,LOW_INDEX_SH,TOTAL_SZARES_SZ,TOTAL_MARKE_SZ,DEAL_AMOUNT_SZ,
VOLUME_SZ,HIGH_INDEX_SZ,LOW_INDEX_SZ``；页端排序 ``REPORT_DATE`` desc。

**与既有 feature 的分工：** ``market_statistics``（通达信口径：规模/成交/投资者三节，
交易所月报抓取）为**最新月份快照**；本 feature 为**逐月时序**（沪深两市分列的股本/
市值/成交额量/指数高低点），与既有宏观组（GDP/CPI/PMI 等）互补，属「证券市场统计」。

**量纲核验（本工单核心，2026-11-14 数值自洽互证，2026-10 沪市）：**

* ``TOTAL_MARKE_SH``（总市值）/``DEAL_AMOUNT_SH``（成交额）单位**亿元**
  （629609.47 亿元 ≈ 62.96 万亿，量级 ✓；月成交 126677.75 亿元 ÷ 约 20 交易日
  ≈ 6333 亿/日 ✓）。
* ``TOTAL_SHARES_SH``（总股本）/``VOLUME_SH``（成交量）单位**亿股**（51839.6 亿股
  ≈ 5.18 万亿股 ✓）；**交叉验证**：总市值 ÷ 总股本 = 629609.47 ÷ 51839.6 =
  12.15 元/股（合理股价量级 ✓）、月成交额 ÷ 月成交量 = 126677.75 ÷ 7826.56 =
  16.18 元/股（成交集中于活跃高价股，量级合理 ✓）。
* ``HIGH_INDEX_SH``/``LOW_INDEX_SH`` 单位**指数点**（2026-10 上证最高 3864.12 /
  最低 3574.27，与 2026-11-13 收盘 3634.35 量级一致 ✓）。
* 深市字段同构（``TOTAL_SZARES_SZ`` = 深市 A 股总股本）。

**不暴露字段（严守「不确定不擅自改」）：** ``TIME``（中文月份文本，与 ISO
``REPORT_DATE`` 重复）→ 不暴露。**当月未结束**（如 2026-11 实测）成交/股本字段为
NULL → 后端跳过该月不发（缺省取最近**已结束**月份起算）。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
_REPORT = "RPT_ECONOMY_STOCK_STATISTICS"
_COLUMNS = (
    "REPORT_DATE,TOTAL_SHARES_SH,TOTAL_MARKE_SH,DEAL_AMOUNT_SH,VOLUME_SH,"
    "HIGH_INDEX_SH,LOW_INDEX_SH,TOTAL_SZARES_SZ,TOTAL_MARKE_SZ,DEAL_AMOUNT_SZ,"
    "VOLUME_SZ,HIGH_INDEX_SZ,LOW_INDEX_SZ"
)

_HEADER = (
    "月份 | 沪市总股本(亿股) | 沪市总市值(亿元) | 沪市成交额(亿元) | 沪市成交量(亿股) | "
    "沪市最高 | 沪市最低 | 深市总股本(亿股) | 深市总市值(亿元) | 深市成交额(亿元) | "
    "深市成交量(亿股) | 深市最高 | 深市最低"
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


def _head(title: str, source: str) -> list[str]:
    return [
        title,
        f"# Source: 东财 datacenter ({source})",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]


def get_stock_trade_statistic(limit: int = 24) -> str:
    """全国股票交易统计月度（东财 RPT_ECONOMY_STOCK_STATISTICS，按月份降序）。

    Args:
        limit: 最多返回月数（缺省 24，按月份降序；当月未结束自动跳过）。
    """
    title = "# 全国股票交易统计"
    cap = max(1, int(limit))
    try:
        r = default_client.get(
            _URL,
            params={
                "reportName": _REPORT,
                "columns": _COLUMNS,
                "pageNumber": 1,
                "pageSize": min(500, cap + 1),  # 多拉 1 页兜住「当月未结束」被跳过
                "sortColumns": "REPORT_DATE",
                "sortTypes": "-1",
                "source": "WEB",
                "client": "WEB",
            },
            timeout=25,
        )
        rows = ((r.json().get("result") or {}).get("data")) or []
    except Exception as exc:  # noqa: BLE001
        logger.warning("stock trade statistic failed: %s", exc)
        return "\n".join(_head(title, "全国股票交易统计") + ["⚠️ 全国股票交易统计接口不可用。"])

    lines = _head(title, "全国股票交易统计")
    kept = 0
    for r0 in rows:
        if kept >= cap:
            break
        # 当月未结束：成交额/成交量字段为 NULL → 跳过（缺省取最近已结束月份起算）
        if _num(r0.get("DEAL_AMOUNT_SH")) is None and _num(r0.get("DEAL_AMOUNT_SZ")) is None:
            continue
        if kept == 0:
            lines.append(_HEADER)
        month = str(r0.get("REPORT_DATE") or "")[:7]
        lines.append(" | ".join([
            month,
            _f(r0.get("TOTAL_SHARES_SH")),
            _f(r0.get("TOTAL_MARKE_SH")),
            _f(r0.get("DEAL_AMOUNT_SH")),
            _f(r0.get("VOLUME_SH")),
            _f(r0.get("HIGH_INDEX_SH")),
            _f(r0.get("LOW_INDEX_SH")),
            _f(r0.get("TOTAL_SZARES_SZ")),
            _f(r0.get("TOTAL_MARKE_SZ")),
            _f(r0.get("DEAL_AMOUNT_SZ")),
            _f(r0.get("VOLUME_SZ")),
            _f(r0.get("HIGH_INDEX_SZ")),
            _f(r0.get("LOW_INDEX_SZ")),
        ]))
        kept += 1
    if not kept:
        lines.append("⚠️ 无数据。")
    return "\n".join(lines)
