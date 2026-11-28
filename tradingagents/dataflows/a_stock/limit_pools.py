"""涨停板行情（Phase 17.06）— 东财 push2ex 五池。

数据源（东财行情中心·涨停板行情，2026-10-02 实测核实）：

* 涨停股池 ``getTopicZTPool``
* 跌停股池 ``getTopicDTPool``
* 炸板股池 ``getTopicZBPool``
* 强势股池 ``getTopicQSPool``
* 次新股池 ``getTopicCXPooll``（注意结尾双 ``l``，官方如此）

公共参数 ``ut``/``dpt=wz.ztzt``/``Pageindex``/``pagesize``/``sort``/``date``；
返回 ``{"data": {"qdate": YYYYMMDD, "tc": n, "pool": [...]}}``。``date`` 传当日 →
服务端归一到最近交易日（当日非交易日则返回最近交易日池）；显式传历史交易日返回该日池。

字段量纲（与行情快照接口 push2 ``stock/get`` 逐项交叉验证，2026-10-02）：

* ``p``/``ztp`` 价格 **×1000**（厘）→ 元（经 akshare `stock_zt_pool_em` 与行情快照 f43 互证：
  002058 p=20200 → 20.20 元）；``zdp``/``hs``/``zf``/``zs``/``lb`` 已是百分数/倍数；
  ``amount`` 成交额**元**；``ltsz``/``tshare`` 流通/总市值**元**（= f117/f116 完全吻合）；
  ``fund``/``fba`` 资金**元**；``pe`` 动态市盈率；``fbt``/``lbt``/``yfbt`` 封板时间 HHMMSS 整数；
  ``zttj`` ``{days, ct}`` 涨停统计「N 天 M 板」；次新池 ``ztp`` 对无涨停价标的为哨兵大数（保留原值）。

本模块把每个池渲染为「标题 + 表头 + 数据行」的 markdown，供 ``_parse_*_pool`` 按列解析。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://push2ex.eastmoney.com/{endpoint}"
_UT = "7eea3edcaed734bea9cbfc24409ed989"

# 每池列定义： (原始字段键, 输出键, 表头, 类型)
# 类型: text / price / pct / ratio / money(元→亿元) / time(HHMMSS) / int / zttj / date8 / bool
_POOLS: dict[str, dict] = {
    "zt_pool": {
        "name": "涨停股池",
        "endpoint": "getTopicZTPool",
        "sort": "fbt:asc",
        "cols": [
            ("c", "code", "代码", "text"),
            ("n", "name", "名称", "text"),
            ("p", "price", "最新价", "price"),
            ("zdp", "change_pct", "涨跌幅", "pct"),
            ("amount", "amount_yi", "成交额", "money"),
            ("ltsz", "float_mv_yi", "流通市值", "money"),
            ("tshare", "total_mv_yi", "总市值", "money"),
            ("hs", "turnover_pct", "换手率", "pct"),
            ("fund", "seal_fund_yi", "封板资金", "money"),
            ("fbt", "first_seal_time", "首次封板", "time"),
            ("lbt", "last_seal_time", "最后封板", "time"),
            ("zbc", "break_count", "炸板次数", "int"),
            ("lbc", "board_count", "连板数", "int"),
            ("zttj", "zt_stat", "涨停统计", "zttj"),
            ("hybk", "industry", "所属行业", "text"),
        ],
    },
    "dt_pool": {
        "name": "跌停股池",
        "endpoint": "getTopicDTPool",
        "sort": "fund:asc",
        "cols": [
            ("c", "code", "代码", "text"),
            ("n", "name", "名称", "text"),
            ("p", "price", "最新价", "price"),
            ("zdp", "change_pct", "涨跌幅", "pct"),
            ("amount", "amount_yi", "成交额", "money"),
            ("ltsz", "float_mv_yi", "流通市值", "money"),
            ("tshare", "total_mv_yi", "总市值", "money"),
            ("pe", "pe", "动态市盈率", "ratio"),
            ("hs", "turnover_pct", "换手率", "pct"),
            ("fund", "seal_fund_yi", "封单资金", "money"),
            ("lbt", "last_seal_time", "最后封板", "time"),
            ("fba", "board_amount_yi", "板上成交额", "money"),
            ("days", "down_days", "连续跌停", "int"),
            ("oc", "open_count", "开板次数", "int"),
            ("hybk", "industry", "所属行业", "text"),
        ],
    },
    "zb_pool": {
        "name": "炸板股池",
        "endpoint": "getTopicZBPool",
        "sort": "fbt:asc",
        "cols": [
            ("c", "code", "代码", "text"),
            ("n", "name", "名称", "text"),
            ("p", "price", "最新价", "price"),
            ("ztp", "limit_price", "涨停价", "price"),
            ("zdp", "change_pct", "涨跌幅", "pct"),
            ("amount", "amount_yi", "成交额", "money"),
            ("ltsz", "float_mv_yi", "流通市值", "money"),
            ("tshare", "total_mv_yi", "总市值", "money"),
            ("hs", "turnover_pct", "换手率", "pct"),
            ("fbt", "first_seal_time", "首次封板", "time"),
            ("zbc", "break_count", "炸板次数", "int"),
            ("zf", "amplitude_pct", "振幅", "pct"),
            ("zs", "speed_pct", "涨速", "pct"),
            ("zttj", "zt_stat", "涨停统计", "zttj"),
            ("hybk", "industry", "所属行业", "text"),
        ],
    },
    "qs_pool": {
        "name": "强势股池",
        "endpoint": "getTopicQSPool",
        "sort": "zdp:desc",
        "cols": [
            ("c", "code", "代码", "text"),
            ("n", "name", "名称", "text"),
            ("p", "price", "最新价", "price"),
            ("ztp", "limit_price", "涨停价", "price"),
            ("zdp", "change_pct", "涨跌幅", "pct"),
            ("amount", "amount_yi", "成交额", "money"),
            ("ltsz", "float_mv_yi", "流通市值", "money"),
            ("tshare", "total_mv_yi", "总市值", "money"),
            ("hs", "turnover_pct", "换手率", "pct"),
            ("lb", "volume_ratio", "量比", "ratio"),
            ("zs", "speed_pct", "涨速", "pct"),
            ("nh", "is_new_high", "是否新高", "bool"),
            ("hybk", "industry", "所属行业", "text"),
            ("zttj", "zt_stat", "涨停统计", "zttj"),
        ],
    },
    "cx_pool": {
        "name": "次新股池",
        "endpoint": "getTopicCXPooll",
        "sort": "ods:asc",
        "cols": [
            ("c", "code", "代码", "text"),
            ("n", "name", "名称", "text"),
            ("p", "price", "最新价", "price"),
            ("ztp", "limit_price", "涨停价", "price"),
            ("zdp", "change_pct", "涨跌幅", "pct"),
            ("amount", "amount_yi", "成交额", "money"),
            ("ltsz", "float_mv_yi", "流通市值", "money"),
            ("tshare", "total_mv_yi", "总市值", "money"),
            ("hs", "turnover_pct", "换手率", "pct"),
            ("ods", "open_days", "开板几日", "int"),
            ("od", "open_date", "开板日期", "date8"),
            ("ipod", "ipo_date", "上市日期", "date8"),
            ("nh", "is_new_high", "是否新高", "bool"),
            ("zttj", "zt_stat", "涨停统计", "zttj"),
            ("hybk", "industry", "所属行业", "text"),
        ],
    },
}


def pool_columns(pool_key: str) -> list[tuple[str, str, str, str]]:
    """返回某池的列定义 ``[(源键, 输出键, 表头, 类型), ...]``（供 parser 复用）。"""
    cfg = _POOLS.get(pool_key)
    return list(cfg["cols"]) if cfg else []


def pool_key_from_title(title: str) -> str | None:
    """从 markdown 标题（如 ``# 涨停股池 | 2026-09-30``）反查池标识。"""
    t = (title or "").lstrip("# ").strip()
    for key, cfg in _POOLS.items():
        if cfg["name"] in t:
            return key
    return None


_NUMERIC_KINDS = {"price", "pct", "ratio", "money", "int"}


def _norm_date(date: str) -> str:
    """``YYYY-MM-DD`` → ``YYYYMMDD``；非法/空 → 今天。"""
    digits = "".join(ch for ch in str(date or "") if ch.isdigit())
    if len(digits) == 8:
        return digits
    return datetime.now().strftime("%Y%m%d")


def _fmt(kind: str, v) -> str:
    if kind == "text":
        return str(v) if v not in (None, "") else "-"
    if kind == "price":
        n = _to_num(v)
        if n is None or n >= 1e8:  # 次新池无涨停价标的用哨兵大数 → 归一为 "-"
            return "-"
        return f"{n / 1000:.2f}"
    if kind == "pct":
        n = _to_num(v)
        return f"{n:.2f}" if n is not None else "-"
    if kind == "ratio":
        n = _to_num(v)
        return f"{n:.2f}" if n is not None else "-"
    if kind == "money":
        n = _to_num(v)
        return f"{n / 1e8:.2f}" if n is not None else "-"
    if kind == "int":
        n = _to_num(v)
        return str(int(n)) if n is not None else "-"
    if kind == "time":
        n = _to_num(v)
        if n is None:
            return "-"
        i = int(n)
        return f"{i // 10000:02d}:{i // 100 % 100:02d}:{i % 100:02d}"
    if kind == "date8":
        s = "".join(ch for ch in str(v or "") if ch.isdigit())
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}" if len(s) == 8 else "-"
    if kind == "bool":
        return "是" if str(v) in ("1", "True", "true") else "否"
    if kind == "zttj":
        if isinstance(v, dict):
            return f"{v.get('days', 0)}天{v.get('ct', 0)}板"
        return "-"
    return str(v) if v not in (None, "") else "-"


def _to_num(v):
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).strip())
    except (ValueError, TypeError):
        return None


def get_limit_pool(pool_key: str, date: str = "", page_size: int = 500) -> str:
    """拉取指定涨停板池并渲染为 markdown 表。

    Args:
        pool_key: ``zt_pool``/``dt_pool``/``zb_pool``/``qs_pool``/``cx_pool``。
        date: 交易日（``YYYY-MM-DD`` 或 ``YYYYMMDD``）；空 → 今天（服务端归一）。
        page_size: 单页条数（池内个股通常 < 300）。

    Returns:
        Markdown（标题携带实际交易日 ``qdate``）。
    """
    cfg = _POOLS.get(pool_key)
    if cfg is None:
        return f"# 涨停板 | 未知池 {pool_key}\n\n⚠️ 无效的池标识。"
    d = _norm_date(date)
    try:
        r = default_client.get(
            _URL.format(endpoint=cfg["endpoint"]),
            params={
                "ut": _UT,
                "dpt": "wz.ztzt",
                "Pageindex": 0,
                "pagesize": int(page_size),
                "sort": cfg["sort"],
                "date": d,
            },
            timeout=20,
        )
        payload = r.json()
    except Exception as exc:  # noqa: BLE001 — 网络异常降级为空
        logger.warning("limit pool %s fetch failed: %s", pool_key, exc)
        return f"# {cfg['name']} | 暂无数据\n\n⚠️ 涨停板行情接口不可用。"

    data = payload.get("data")
    pool = (data or {}).get("pool") or []
    qdate = str((data or {}).get("qdate") or "")
    trade_date = f"{qdate[:4]}-{qdate[4:6]}-{qdate[6:8]}" if len(qdate) == 8 else "-"

    lines = [
        f"# {cfg['name']} | {trade_date}",
        "# Source: 东财 push2ex 涨停板行情",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]
    if not pool:
        lines.append("⚠️ 该交易日无数据（可能非交易日或池为空）。")
        return "\n".join(lines)

    cols = cfg["cols"]
    lines.append("序号 | " + " | ".join(h for _, _, h, _ in cols))
    for i, row in enumerate(pool, 1):
        cells = [str(i)] + [_fmt(kind, row.get(src)) for src, _, _, kind in cols]
        lines.append(" | ".join(cells))
    return "\n".join(lines)
