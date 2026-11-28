"""指数成分股（Phase 17.08）— 东财数据中心 RPT_INDEX_TS_COMPONENT。

数据源（东财数据中心·成分股数据，2026-10-02 实测核实 code=0）：

* ``https://datacenter-web.eastmoney.com/api/data/v1/get``
  ``reportName=RPT_INDEX_TS_COMPONENT``（13 个宽基指数各一行/成分股，单快照）。

``TYPE`` 指数编码（取自页 JS ``TypeMap``）：

======  ========  ======  ========  ========
TYPE    指数       成分数  WEIGHT    默认排序
======  ========  ======  ========  ========
1       沪深300    300     有         WEIGHT ↓
2       上证50     50      有         WEIGHT ↓
3       中证500    500     有         WEIGHT ↓
4       科创50     50      有         WEIGHT ↓
5       中证A50    50      无         FREE_CAP ↓
6       中证A500   500     无         FREE_CAP ↓
7       中证1000   1000    无         FREE_CAP ↓
8       深证50     50      无         FREE_CAP ↓
9       中小100    100     无         FREE_CAP ↓
10      北证50     50      无         FREE_CAP ↓
11      上证180    180     无         FREE_CAP ↓
12      中证A100   100     无         FREE_CAP ↓
13      中证2000   2000    无         FREE_CAP ↓
======  ========  ======  ========  ========

已核验字段（2026-09-30 快照；沪深300 Top 中际旭创 WEIGHT 3.67 / 茅台 3.13）：

* ``SECURITY_CODE``/``SECURITY_NAME_ABBR`` 代码/简称；``MAXTRADEDATE`` 快照日。
* ``CLOSE_PRICE`` 最新价（元）；``CHANGE_RATE`` 涨跌幅（**小数**→×100 百分数）。
* ``WEIGHT`` 权重（**已是百分数**；仅 TYPE 1–4 有值，其余为 ``None`` → 归一「-」）。
* ``INDUSTRY``/``REGION`` 所属行业/地区；``EPS``/``BPS`` 每股收益/净资产（元）。
* ``ROE`` 净资产收益率（**已是百分数**）。
* ``TOTAL_SHARES``/``FREE_SHARES`` 总股本/流通股本（**亿股**）；
  ``FREE_CAP`` 流通市值（**亿元**）。

市场-指数型（个股过滤无意义）；日频快照 → 默认 TTL。``pageSize`` 服务端上限 500/页，
本模块自动分页取全量（≤ ``page_size``）。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
_REPORT = "RPT_INDEX_TS_COMPONENT"

# TYPE → (指数名, 默认排序字段, 排序方向)。WEIGHT 仅 TYPE 1–4 有值。
_INDICES: dict[int, tuple[str, str, str]] = {
    1: ("沪深300", "WEIGHT", "-1"),
    2: ("上证50", "WEIGHT", "-1"),
    3: ("中证500", "WEIGHT", "-1"),
    4: ("科创50", "WEIGHT", "-1"),
    5: ("中证A50", "FREE_CAP", "-1"),
    6: ("中证A500", "FREE_CAP", "-1"),
    7: ("中证1000", "FREE_CAP", "-1"),
    8: ("深证50", "FREE_CAP", "-1"),
    9: ("中小100", "FREE_CAP", "-1"),
    10: ("北证50", "FREE_CAP", "-1"),
    11: ("上证180", "FREE_CAP", "-1"),
    12: ("中证A100", "FREE_CAP", "-1"),
    13: ("中证2000", "FREE_CAP", "-1"),
}

_NAME_TO_TYPE = {v[0]: k for k, v in _INDICES.items()}
_DEFAULT_TYPE = 1

# (源键, 输出键, 表头, 类型)；类型 ∈ text/price/pct/num/int
_COLS: list[tuple[str, str, str, str]] = [
    ("SECURITY_CODE", "code", "代码", "text"),
    ("SECURITY_NAME_ABBR", "name", "简称", "text"),
    ("CLOSE_PRICE", "close", "最新价", "price"),
    ("CHANGE_RATE", "change_pct", "涨跌幅", "pct"),
    ("WEIGHT", "weight", "权重", "pct"),
    ("INDUSTRY", "industry", "所属行业", "text"),
    ("REGION", "region", "地区", "text"),
    ("EPS", "eps", "每股收益", "num"),
    ("BPS", "bps", "每股净资产", "num"),
    ("ROE", "roe", "净资产收益率", "pct"),
    ("TOTAL_SHARES", "total_shares", "总股本(亿股)", "num"),
    ("FREE_SHARES", "free_shares", "流通股本(亿股)", "num"),
    ("FREE_CAP", "free_cap", "流通市值(亿元)", "num"),
]

_NUMERIC_KINDS = {"price", "pct", "num", "int"}

_COLUMNS_SELECT = ",".join(src for src, _, _, _ in _COLS) + ",MAXTRADEDATE"


def _num(v) -> float | None:
    if v is None or isinstance(v, bool):
        return None
    try:
        return float(v)
    except (ValueError, TypeError):
        return None


def _fmt(kind: str, v) -> str:
    n = _num(v)
    if kind == "text":
        return str(v) if v not in (None, "") else "-"
    if n is None:
        return "-"
    if kind == "price":
        return f"{n:.2f}"
    if kind == "pct":
        return f"{n:.2f}"
    if kind == "int":
        return str(int(n))
    return f"{n:.2f}"  # num


def index_columns(index_key: int) -> list[tuple[str, str, str, str]]:
    """供 parser 复用：某指数的列定义（源键/输出键/表头/类型）。"""
    return _COLS


def index_key_from_title(title: str) -> int | None:
    """从 markdown 标题（``# 沪深300成分股 | …``）反查指数 TYPE。"""
    for name, t in _NAME_TO_TYPE.items():
        if f"{name}成分股" in title:
            return t
    return None


def _resolve_type(index) -> int:
    """指数参数解析：接受 TYPE 整数、数字串或指数名。"""
    if index in (None, "", "-"):
        return _DEFAULT_TYPE
    s = str(index).strip()
    if s.isdigit():
        t = int(s)
        if t in _INDICES:
            return t
    if s in _NAME_TO_TYPE:
        return _NAME_TO_TYPE[s]
    # 容忍「沪深300成分股」等带后缀写法
    for name, t in _NAME_TO_TYPE.items():
        if name in s:
            return t
    return _DEFAULT_TYPE


def get_index_constituents(index="", page_size: int = 2000) -> str:
    """指数成分股（东财数据中心，单快照；>500 条自动分页）。

    Args:
        index: 指数 TYPE 编码 / 数字串 / 指数名（如 ``"1"``、``"沪深300"``）；空 → 沪深300。
        page_size: 最多返回条数（默认 2000，覆盖最大指数中证2000）。
    """
    t = _resolve_type(index)
    name, sort_col, sort_type = _INDICES[t]

    title = f"# {name}成分股"
    cap = max(1, int(page_size))
    per_page = min(500, cap)  # 东财 datacenter 单页上限 500
    rows: list[dict] = []
    try:
        page = 1
        while len(rows) < cap:
            params = {
                "reportName": _REPORT,
                "columns": _COLUMNS_SELECT,
                "filter": f'(TYPE="{t}")',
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
    except Exception as exc:  # noqa: BLE001
        logger.warning("index constituents fetch failed for %s: %s", t, exc)
        if not rows:
            return f"{title}\n\n⚠️ 指数成分股接口不可用。"

    rows = rows[:cap]

    trade_date = ""
    for row in rows:
        if row.get("MAXTRADEDATE"):
            trade_date = str(row["MAXTRADEDATE"])[:10]
            break
    if trade_date:
        title = f"{title} | {trade_date}"

    lines = [
        title,
        "# Source: 东财 datacenter RPT_INDEX_TS_COMPONENT",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)

    lines.append("序号 | " + " | ".join(h for _, _, h, _ in _COLS))
    for i, row in enumerate(rows, start=1):
        cells = [str(i)] + [_fmt(kind, row.get(src)) for src, _, _, kind in _COLS]
        lines.append(" | ".join(cells))
    return "\n".join(lines)
