"""个股大笔成交复盘（Phase 17.68）— 腾讯 T-1 日分笔归档。

数据源（腾讯分笔成交，2026-11-28 实测核实）：
``http://stock.gtimg.cn/data/index.php?appn=detail&action=data&c={sh|sz|bj}{code}&p={page}``，
响应 ``v_detail_data_{code}=[总笔数,"序号/时间/价格/涨跌/量(手)/额(元)/B|S|M|…"]``。

**接口形态（实测）：**
* 每 page 70 笔、页内时间正序；p 越大越新；越界返回空串。
* 数据为 **T-1 交易日全天分笔归档**（盘中当天数据不在此接口——腾讯免费接口族无
  当天实时逐笔）；尾盘大单是短线复盘的核心素材，故定位为「昨日大笔成交复盘」。
* 买卖标志：``B``=买盘主动、``S``=卖盘主动、``M``=中性盘。

**量纲核验（2026-11-28 贵州茅台 sh600519 p=61 实测）：**
* 每笔 ``4270/14:50:42/1479.99/0.02/31/4587699/B``：序号/时间/价格(元)/相对前笔
  涨跌(元)/量(**手**)/额(**元**)/方向。
* 量 31 手 × 100 × 价格 1479.99 ≈ 458.8 万 ≈ 额字段 4587699 ✓（手→股 ×100）。

**不暴露字段：** 相对前笔涨跌（可由价格序列派生）；序号（内部行号）。
"""

from __future__ import annotations

import json
import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "http://stock.gtimg.cn/data/index.php"
_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
_NO_PROXY = {"http": None, "https": None}
_PAGE_SIZE = 70


def _head(title: str, source: str) -> list[str]:
    return [
        title,
        f"# Source: 腾讯分笔 ({source})",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]


def _num(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        return float(v)
    except (ValueError, TypeError):
        return None


def _tencent_code(ticker: str) -> str:
    """6 位代码 → 腾讯市场前缀代码（6/9→sh、4/8→bj、其余 sz）。"""
    c = str(ticker or "").strip().split(".")[0]
    if not (c.isdigit() and len(c) == 6):
        return ""
    if c.startswith(("6", "9")):
        return f"sh{c}"
    if c.startswith(("4", "8")):
        return f"bj{c}"
    return f"sz{c}"


def _fetch_page(code: str, page: int) -> list[dict]:
    """拉一页分笔（70 笔）；越界/失败返回空。"""
    try:
        r = default_client.get(
            _URL,
            params={"appn": "detail", "action": "data", "c": code, "p": page},
            headers={"User-Agent": _UA},
            timeout=15,
        )
        r.encoding = "gbk"
        body = r.text.split("=", 1)[1].strip().strip(";") if "=" in r.text else ""
        if not body.startswith("["):
            return []
        arr = json.loads(body)
        data = arr[1] if len(arr) > 1 else ""
        out: list[dict] = []
        for t in data.split("|"):
            parts = t.split("/")
            if len(parts) < 7:
                continue
            out.append({
                "time": parts[1],
                "price": _num(parts[2]),
                "vol": _num(parts[4]),
                "amount": _num(parts[5]),
                "side": parts[6].strip(),
            })
        return out
    except Exception as exc:  # noqa: BLE001
        logger.debug("tick page %s failed: %s", page, exc)
        return []


def _find_latest_page(code: str) -> int:
    """二分探最新有数据的页码（单调：≤最新页有数据、>最新页空；O(log 页数)）。

    上限 100 页（7000 笔 ≈ 17 个交易日）。注意：当天盘中数据不在此接口，
    最新页对应最近已完成交易日。
    """
    lo, hi = 1, 100
    latest = 0
    while lo <= hi:
        mid = (lo + hi) // 2
        if _fetch_page(code, mid):
            latest = mid
            lo = mid + 1
        else:
            hi = mid - 1
    return latest


_HEADER = (
    "时间 | 方向 | 价格(元) | 成交量(手) | 成交额(万)"
)

_SIDE_LABEL = {"B": "买入", "S": "卖出", "M": "中性"}


def get_tick_big_trades(ticker: str, threshold: float = 2_000_000, pages: int = 3) -> str:
    """昨日大笔成交复盘（腾讯 T-1 分笔归档，按成交额过滤，时间倒序）。

    Args:
        ticker: 6 位证券代码（必填）。
        threshold: 单笔成交额门槛（元，缺省 200 万）。
        pages: 从最新页向前拉取的页数（每页 70 笔，缺省 3 页 ≈ 尾盘区间）。
    """
    code = _tencent_code(ticker)
    title = f"# 大笔成交复盘 | {code or ticker}"
    if not code:
        return "\n".join(_head(title, "腾讯分笔") + ["⚠️ 需要有效的 6 位证券代码。"])
    cap = max(1, int(pages))
    th = max(0.0, float(threshold))

    max_page = _find_latest_page(code)
    if max_page == 0:
        return "\n".join(_head(title, "腾讯分笔") + ["⚠️ 分笔接口不可用或无数据。"])

    # 从旧页到新页顺序拼接（整体时间正序），按额过滤，再反转出时间倒序
    collected: list[dict] = []
    for page in range(max(1, max_page - cap + 1), max_page + 1):
        collected.extend(_fetch_page(code, page))
    big = [t for t in collected if (t.get("amount") or 0) >= th]
    big.reverse()

    lines = _head(title, "腾讯分笔")
    if not big:
        lines.append(f"⚠️ 最近 {cap} 页（{cap * _PAGE_SIZE} 笔）内无成交额 ≥ {th / 1e4:.0f} 万的大笔成交。")
        return "\n".join(lines)

    lines.append(_HEADER)
    for t in big[: cap * _PAGE_SIZE]:
        side = t.get("side") or "-"
        direction = _SIDE_LABEL.get(side, side)
        amt = t.get("amount") or 0
        price = t.get("price")
        vol = t.get("vol")
        lines.append(" | ".join([
            t.get("time") or "-",
            direction,
            f"{price:.2f}" if price is not None else "-",
            str(int(vol)) if vol is not None else "-",
            f"{amt / 1e4:.1f}",
        ]))
    return "\n".join(lines)
