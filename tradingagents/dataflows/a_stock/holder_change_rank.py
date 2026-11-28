"""股东/高管增减持排名（Phase 17.10）— 东财数据中心 gdggcg 域。

数据源（东财数据中心·股东高管持股 ``data.eastmoney.com/gdggcg/``，2026-10-02 实测核实 code=0）：

* ``RPTA_WEB_GDGGLB``  股东增减持排名（**股东**口径，reportName 自页 JS ``gdlist.js`` 提取）
* ``RPTA_WEB_GGGGLB``  高管持股变动排名（**高管**口径，reportName 自 ``default.js`` 提取）

两报表**同构**（AGSZBHXS/SCODE/SNAME/GFSL/ZB/GFJE/ZJCJJ/TYPE/JYCS/TRADEDATE），
仅两处不同——``GFSL`` 量纲与标题：

* ``RPTA_WEB_GDGGLB``：``GFSL`` 为**万股**（页 JS ``numFormat(v.GFSL * 10000)``，
  南京银行 34997.8797 万股 ×1e4 = 3.5 亿股，GFJE÷股数 = 11.0967 = ZJCJJ 互证）。
* ``RPTA_WEB_GGGGLB``：``GFSL`` 已是**股**（页 JS ``numFormat(v.GFSL)``
  克来机电 4550000 股，GFJE÷股数 = 14.7046 = ZJCJJ 互证）。
  → 本模块统一归一为**股**输出（股东 ×1e4，高管原样）。

已核验字段（页 JS 列定义 + 数值自洽三重互证）：

* ``GFJE`` 增减持金额（**元**，带符号）；``ZB`` 占最新流通市值比例（**小数→×100**）；
  ``ZJCJJ`` 增减持均价（**元/股**，= GFJE ÷ 股数）；``JYCS`` 交易次数；``TRADEDATE`` 快照日。
* ``AGSZBHXS`` 语义未核实（页表格未展示）→ **不暴露**（严守「不确定不擅自改」）。

过滤语法（页 ``gdlist.html`` 控件 data 值原样）：

* 方向：``(GFSL>0)`` 净增持 / ``(GFSL<0)`` 净减持。
* 区间：``(TYPE="1")`` 近一月 / ``("2")`` 近一季 / ``("3")`` 近半年 / ``("4")`` 近一年
  （页 ``time_type_ul`` 一个月/一季度/半年/一年）。
* **方向与区间不可与个股过滤同给**：``(SCODE="600519")(TYPE="1")`` → ``code:9201``；
  个股模式只给 ``(SCODE="…")``（服务端固定返回近一年 TYPE=4 行）。
* 排序 ``GFJE``：净增持 **-1**（金额降序）；净减持 **+1**（升序 = 减持额最大在前，
  页面固定 -1 会把最小减持排在首位，此处按「榜首=最大」语义修正并留档）。

两种模式：

* 排名模式（``ticker`` 空/哨兵）：方向 × 区间 × 两口径，``GFJE`` 榜。
* 个股模式（``ticker`` 为 6 位代码）：该股近一年（TYPE=4）股东/高管增减持汇总行。

快照日频 → TTL 默认。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"

# kind → (reportName, 标题, GFSL→股 乘数)
_KINDS: dict[str, tuple[str, str, float]] = {
    "shareholder": ("RPTA_WEB_GDGGLB", "股东增减持排名", 1e4),
    "executive": ("RPTA_WEB_GGGGLB", "高管持股变动排名", 1.0),
}
_NAME_TO_KIND = {name: kind for kind, (_, name, _) in _KINDS.items()}
_DEFAULT_KIND = "shareholder"

_DIRECTIONS: dict[str, tuple[str, str]] = {
    "increase": ("(GFSL>0)", "净增持"),
    "decrease": ("(GFSL<0)", "净减持"),
}
_NAME_TO_DIRECTION = {name: key for key, (_, name) in _DIRECTIONS.items()}

_PERIODS: dict[str, str] = {
    "1": "近一月",
    "2": "近一季",
    "3": "近半年",
    "4": "近一年",
}
_NAME_TO_PERIOD = {name: key for key, name in _PERIODS.items()}
_DEFAULT_PERIOD = "1"

_HEADER = (
    "代码 | 简称 | 增减持金额(元) | 占流通市值比 | 增减持股数(股) | 增减持均价(元) | 交易次数"
)


def _fmt_int(v) -> str:
    if v is None or isinstance(v, bool):
        return "-"
    try:
        return str(int(round(float(v))))
    except (ValueError, TypeError):
        return "-"


def _fmt_float(v, dp: int = 2) -> str:
    if v is None or isinstance(v, bool):
        return "-"
    try:
        return f"{float(v):.{dp}f}"
    except (ValueError, TypeError):
        return "-"


def _d10(v) -> str:
    s = str(v or "").strip()
    return s[:10] if s else "-"


def _row_line(row: dict, shares_mult: float) -> str:
    shares = row.get("GFSL")
    if shares is not None:
        try:
            shares = float(shares) * shares_mult
        except (ValueError, TypeError):
            shares = None
    ratio = row.get("ZB")
    try:
        ratio_txt = _fmt_float(float(ratio) * 100) if ratio is not None else "-"
    except (ValueError, TypeError):
        ratio_txt = "-"
    return " | ".join([
        str(row.get("SCODE") or "-"),
        str(row.get("SNAME") or "-"),
        _fmt_int(row.get("GFJE")),
        ratio_txt,
        _fmt_int(shares),
        _fmt_float(row.get("ZJCJJ")),
        _fmt_int(row.get("JYCS")),
    ])


def get_holder_change_rank(
    kind: str = "shareholder",
    direction: str = "increase",
    period: str = "1",
    ticker: str = "",
    page_size: int = 100,
) -> str:
    """股东/高管增减持排名（方向 × 区间榜 / 个股近一年汇总）。

    Args:
        kind: ``shareholder`` 股东增减持排名 / ``executive`` 高管持股变动排名。
        direction: ``increase`` 净增持 / ``decrease`` 净减持（仅排名模式生效）。
        period: ``1`` 近一月 / ``2`` 近一季 / ``3`` 近半年 / ``4`` 近一年（仅排名模式）。
        ticker: 6 位个股代码；非空 → 个股模式（近一年汇总，方向/区间参数被忽略）。
        page_size: 最多返回条数（默认 100，服务端 500/页，超出自动分页）。
    """
    kind = kind if kind in _KINDS else _DEFAULT_KIND
    report, kind_name, shares_mult = _KINDS[kind]

    t = str(ticker or "").strip()
    per_stock = t.isdigit() and len(t) == 6 and not t.startswith("000000")

    cap = max(1, int(page_size))
    per_page = min(500, cap)
    rows: list[dict] = []

    if per_stock:
        filter_str = f'(SCODE="{t}")'
        title = f"# {kind_name} | {t}"
        sort_types = "-1"
    else:
        direction = direction if direction in _DIRECTIONS else "increase"
        direction_filter, direction_name = _DIRECTIONS[direction]
        period = str(period) if str(period) in _PERIODS else _DEFAULT_PERIOD
        period_name = _PERIODS[period]
        filter_str = f'{direction_filter}(TYPE="{period}")'
        # 减持榜按 GFJE 升序才能让「减持额最大」居首（见模块头注释）
        sort_types = "-1" if direction == "increase" else "1"
        title = f"# {kind_name} | {direction_name} | {period_name}"

    try:
        page = 1
        while len(rows) < cap:
            r = default_client.get(
                _URL,
                params={
                    "reportName": report,
                    "columns": "ALL",
                    "filter": filter_str,
                    "pageNumber": page,
                    "pageSize": per_page,
                    "sortColumns": "GFJE",
                    "sortTypes": sort_types,
                    "source": "WEB",
                    "client": "WEB",
                },
                timeout=25,
            )
            batch = ((r.json().get("result") or {}).get("data")) or []
            if not batch:
                break
            rows.extend(batch)
            if len(batch) < per_page:
                break
            page += 1
    except Exception as exc:  # noqa: BLE001
        logger.warning("holder change rank fetch failed for %s/%s: %s", kind, t or "(rank)", exc)
        if not rows:
            return f"{title}\n\n⚠️ 增减持排名接口不可用。"

    rows = rows[:cap]

    trade_date = _d10(rows[0].get("TRADEDATE")) if rows else ""
    if trade_date:
        title = f"{title} | {trade_date}"

    lines = [
        title,
        f"# Source: 东财 datacenter {report}",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)

    lines.append(_HEADER)
    for row in rows:
        lines.append(_row_line(row, shares_mult))
    return "\n".join(lines)
