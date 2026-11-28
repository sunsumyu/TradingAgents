"""资金流向历史（Phase 17.29）— 东财 push2his fflow daykline 域。

数据源（东财行情中心·资金流向，2026-10-04 实测核实 rc=0）：

* 页面 ``https://data.eastmoney.com/zjlx/detail.html``（个股资金流历史）：
  ``push2his.eastmoney.com/api/qt/stock/fflow/daykline/get``，``klt=101``（日频），
  ``secid`` 为个股 ``1.6xxxxx``（沪）/``0.0xxxxx``（深/北）。
* 页面 ``https://data.eastmoney.com/zjlx/dpzjlx.html``（大盘资金流，页 JS
  ``newstatic/js/zjlx/dapan.js``）：同一 endpoint，``secid`` 为指数
  ``1.000001``（上证指数）/``0.399001``（深证成指）。

**与既有 feature 的分工：** ``industry_fund_flow``/``concept_fund_flow``（Phase 12.01，
datacenter 报表）为**板块当日**主力净流入排名；``northbound_flow``/``hsgt_flow`` 为北向。
本模块补齐**时间序列**——个股逐日主力/超大单/大单/中单/小单净流入历史 + 大盘（沪/深）
逐日主力净流入历史，口径互补不重叠。

**量纲核验（本工单核心，2026-10-04 数值互证，贵州茅台 600519 / 上证指数）：**

kline 串逗号切分后（fields2=f51..f63）：

* ``[1]`` 主力净额、``[2]`` 小单净额、``[3]`` 中单净额、``[4]`` 大单净额、``[5]``
  超大单净额，单位**元** → 后端 **÷1e8 转亿元**。恒等式核验：主力 = 大单 + 超大单
  （茅台 2026-09-30：121427904 + 412137616 = 533565520 ✓）；主力 + 小单 + 中单 = 0
  （533565520 − 539065 − 533026464 ≈ 0 ✓）。
* ``[6]`` 主力净占比、``[7]`` 小单净占比、``[8]`` 中单净占比、``[9]`` 大单净占比、
  ``[10]`` 超大单净占比，**已是百分数**（茅台 2026-09-30：大单 2.53% + 超大单 8.59% =
  主力 11.12% ✓；四类占比合计 ≈ 0 ✓）。
* ``[11]`` 收盘价（茅台 2026-09-30 1258.62 元，与估值分析序列一致 ✓）、``[12]`` 涨跌幅
  **已是百分数**。

**不暴露字段（严守「不确定不擅自改」）：** ``f64``/``f65``（实测恒 0.00，语义未核实）
→ 不暴露。
"""

from __future__ import annotations

import logging
import threading
import time
from datetime import datetime

import requests as std_requests

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get"
# push2his 与 push2 同为 TLS 指纹敏感的 CDN（见 eastmoney_client.py），域名直连
# 偶发 SSL record layer failure / read timeout 时降级 IP 直连（Host 头区分子域）。
_PUSH2HIS_IPS = (
    "47.112.165.11",   # 阿里云
    "43.144.251.121",  # 腾讯云
)
_UT = "b2884a393a59ad64002292a3e90d46a5"
_FIELDS1 = "f1,f2,f3,f7"
# f51 日期 | f52 主力净额 | f53 小单净额 | f54 中单净额 | f55 大单净额 | f56 超大单净额
# f57 主力净占比 | f58 小单净占比 | f59 中单净占比 | f60 大单净占比 | f61 超大单净占比
# f62 收盘价 | f63 涨跌幅
_FIELDS2 = "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63"

_SH = "1.000001"   # 上证指数
_SZ = "0.399001"   # 深证成指

_STOCK_HEADER = (
    "日期 | 收盘价(元) | 涨跌幅(%) | 主力净流入(亿元) | 主力净占比(%) | "
    "超大单净流入(亿元) | 超大单净占比(%) | 大单净流入(亿元) | 大单净占比(%) | "
    "中单净流入(亿元) | 中单净占比(%) | 小单净流入(亿元) | 小单净占比(%)"
)
_MARKET_HEADER = (
    "日期 | 上证主力净流入(亿元) | 上证主力净占比(%) | 上证收盘 | 上证涨跌幅(%) | "
    "深证主力净流入(亿元) | 深证主力净占比(%) | 深证收盘 | 深证涨跌幅(%)"
)


def _num(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        return float(v)
    except (ValueError, TypeError):
        return None


def _yi(v, dp: int = 2) -> str:
    """元 → 亿元。"""
    n = _num(v)
    if n is None:
        return "-"
    return f"{n / 1e8:.{dp}f}"


def _f(v, dp: int = 2) -> str:
    n = _num(v)
    if n is None:
        return "-"
    return f"{n:.{dp}f}"


def _secid(code: str) -> str:
    c = str(code or "").strip().split(".")[0]
    if not c.isdigit() or len(c) != 6:
        return ""
    return f"1.{c}" if c.startswith(("6", "9")) else f"0.{c}"


def _fflow_klines_via_ip(params: dict, timeout: float = 12) -> list | None:
    """IP 直连降级（绕过 TLS 指纹检测），返回原始 klines 或 None（全失败）。"""
    path = "/api/qt/stock/fflow/daykline/get"
    for ip in _PUSH2HIS_IPS:
        try:
            r = std_requests.get(
                f"https://{ip}{path}",
                params=params,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                    "Referer": "https://quote.eastmoney.com/",
                    "Host": "push2his.eastmoney.com",
                },
                timeout=timeout,
                verify=False,
            )
            if r.status_code == 200:
                return (r.json().get("data") or {}).get("klines") or []
        except Exception as e:  # noqa: BLE001
            logger.debug("push2his IP %s failed: %s", ip, e)
            continue
    return None


def _fflow_rows(secid: str, lmt: int) -> list[list[str]]:
    """拉取 fflow daykline 并按逗号切分；失败/无数据返回空表。"""
    if not secid:
        return []
    params = {
        "secid": secid,
        "lmt": max(1, int(lmt)),
        "klt": "101",
        "fields1": _FIELDS1,
        "fields2": _FIELDS2,
        "ut": _UT,
    }
    klines = None
    try:
        r = default_client.get(_URL, params=params, timeout=20)
        klines = ((r.json().get("data") or {}).get("klines")) or []
    except Exception as exc:  # noqa: BLE001
        logger.info("fflow daykline %s via domain failed (%s), trying IP direct", secid, exc)
        klines = _fflow_klines_via_ip(params)
    if klines is None:
        return []
    out = []
    for line in klines:
        parts = str(line).split(",")
        if len(parts) >= 13:
            out.append(parts[:13])
    return out


def _head(title: str, source: str) -> list[str]:
    return [
        title,
        f"# Source: 东财 push2his ({source})",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]


def get_stock_fund_flow_hist(ticker: str, days: int = 60) -> str:
    """个股资金流历史（东财 push2his fflow daykline，亿元）。

    Args:
        ticker: 6 位证券代码。
        days: 最多返回交易日数（默认 60，按日期升序）。
    """
    code = str(ticker or "").strip().split(".")[0]
    title = f"# 个股资金流历史 | {code}"
    rows = _fflow_rows(_secid(code), days)
    if not rows:
        return "\n".join(
            _head(title, "个股资金流历史") + ["⚠️ 个股资金流接口不可用或代码无效。"]
        )
    lines = _head(title, "个股资金流历史")
    lines.append(_STOCK_HEADER)
    for p in rows:
        lines.append(" | ".join([
            p[0],                    # 日期
            _f(p[11]),               # 收盘价（元）
            _f(p[12]),               # 涨跌幅（已是百分数）
            _yi(p[1]), _f(p[6]),     # 主力 净额(亿元)/净占比(%)
            _yi(p[5]), _f(p[10]),    # 超大单
            _yi(p[4]), _f(p[9]),     # 大单
            _yi(p[3]), _f(p[8]),     # 中单
            _yi(p[2]), _f(p[7]),     # 小单
        ]))
    return "\n".join(lines)


def get_market_fund_flow_hist(days: int = 60) -> str:
    """大盘资金流历史（东财 push2his fflow daykline，沪/深，亿元）。

    Args:
        days: 最多返回交易日数（默认 60，按日期升序）。
    """
    title = "# 大盘资金流历史"
    sh = {p[0]: p for p in _fflow_rows(_SH, days)}
    sz = {p[0]: p for p in _fflow_rows(_SZ, days)}
    if not sh and not sz:
        return "\n".join(_head(title, "大盘资金流历史") + ["⚠️ 大盘资金流接口不可用。"])

    dates = sorted(set(sh) | set(sz))
    lines = _head(title, "大盘资金流历史")
    lines.append(_MARKET_HEADER)
    for d in dates[-max(1, int(days)):]:
        shp, szp = sh.get(d), sz.get(d)
        lines.append(" | ".join([
            d,
            _yi(shp[1]) if shp else "-", _f(shp[6]) if shp else "-",
            _f(shp[11]) if shp else "-", _f(shp[12]) if shp else "-",
            _yi(szp[1]) if szp else "-", _f(szp[6]) if szp else "-",
            _f(szp[11]) if szp else "-", _f(szp[12]) if szp else "-",
        ]))
    return "\n".join(lines)


# ── 板块资金流历史（Phase 17.40） ────────────────────────────────────────────

# 东财板块体系：m:90+t:2 行业（496）/ m:90+t:3 概念（554），BK 代码 + 名称。
# 2026-11-19 实测核实（clst 域名直连可用）；板块清单内存缓存 1h。
_BOARD_LIST_URL = "https://push2.eastmoney.com/api/qt/clist/get"
_BOARD_FS = {"industry": "m:90+t:2", "concept": "m:90+t:3"}
_BOARD_LIST_TTL = 3600.0
_board_list_lock = threading.Lock()
_board_list_cache: dict[str, tuple[float, dict[str, str]]] = {}  # kind -> (ts, {name: BK})


def _fetch_board_list(kind: str) -> dict[str, str]:
    """板块名称 → BK 代码映射（clist 全集，IP 直连降级，内存缓存 1h）。"""
    kind = kind if kind in _BOARD_FS else "industry"
    with _board_list_lock:
        cached = _board_list_cache.get(kind)
        if cached and time.time() - cached[0] < _BOARD_LIST_TTL:
            return cached[1]

    params = {
        "pn": 1, "pz": 100, "po": 1, "np": 1, "ut": _UT, "fltt": 2, "invt": 2,
        "fid": "f3", "fs": _BOARD_FS[kind], "fields": "f12,f14",
    }
    mapping: dict[str, str] = {}
    for _attempt in range(3):
        try:
            r = default_client.get(_BOARD_LIST_URL, params=params, timeout=10)
            batch = ((r.json().get("data") or {}).get("diff")) or []
            if batch:
                for row in batch:
                    code = str(row.get("f12") or "").strip()
                    name = str(row.get("f14") or "").strip()
                    if code and name:
                        mapping[name] = code
        except Exception as exc:  # noqa: BLE001
            logger.debug("board list domain failed: %s", exc)
        if mapping:
            break
        for ip in _PUSH2HIS_IPS:
            try:
                r = std_requests.get(
                    f"https://{ip}/api/qt/clist/get",
                    params=params,
                    headers={
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                        "Referer": "https://quote.eastmoney.com/",
                        "Host": "push2.eastmoney.com",
                    },
                    timeout=10,
                    verify=False,
                    proxies={"http": None, "https": None},
                )
                batch = ((r.json().get("data") or {}).get("diff")) or []
                for row in batch:
                    code = str(row.get("f12") or "").strip()
                    name = str(row.get("f14") or "").strip()
                    if code and name:
                        mapping[name] = code
                if mapping:
                    break
            except Exception as exc:  # noqa: BLE001
                logger.debug("board list ip %s failed: %s", ip, exc)
        if mapping:
            break
        time.sleep(0.3)

    if mapping:
        with _board_list_lock:
            _board_list_cache[kind] = (time.time(), mapping)
    return mapping


def _resolve_board(kind: str, board: str) -> tuple[str, str] | None:
    """板块名称 → (BK 代码, 实际名称)；精确优先，模糊 contains 次之。"""
    mapping = _fetch_board_list(kind)
    target = str(board or "").strip()
    if target in mapping:
        return mapping[target], target
    for name, code in mapping.items():
        if target and target in name:
            return code, name
    return None


_BOARD_HIST_HEADER = (
    "日期 | 板块指数收盘 | 涨跌幅(%) | 主力净流入(亿) | 主力净占比(%) | "
    "超大单净流入(亿) | 超大单净占比(%) | 大单净流入(亿) | 大单净占比(%) | "
    "中单净流入(亿) | 中单净占比(%) | 小单净流入(亿) | 小单净占比(%)"
)


def get_board_fund_flow_hist(board: str = "半导体", kind: str = "industry", days: int = 60) -> str:
    """板块资金流历史（东财 push2his fflow daykline，secid=90.BKxxxx，亿元）。

    Args:
        board: 板块名称（精确或模糊匹配东财行业/概念体系，缺省「半导体」）。
        kind: ``industry`` 行业 / ``concept`` 概念（缺省 industry）。
        days: 最多返回交易日数（默认 60，按日期升序）。
    """
    kind = kind if kind in _BOARD_FS else "industry"
    title = "# 板块资金流历史 | " + str(board or "").strip()
    resolved = _resolve_board(kind, board)
    if not resolved:
        return "\n".join(
            _head(title, "板块资金流历史")
            + [f"⚠️ 未找到板块「{board}」（{ '行业' if kind == 'industry' else '概念' }体系），请检查名称。"]
        )
    bk, actual = resolved
    klines = _fflow_rows(f"90.{bk}", days)
    if not klines:
        return "\n".join(_head(title, "板块资金流历史") + ["⚠️ 板块资金流历史接口不可用。"])

    title = f"# 板块资金流历史 | {actual} | {bk}"
    lines = _head(title, "板块资金流历史")
    lines.append(_BOARD_HIST_HEADER)
    for p in klines:
        lines.append(" | ".join([
            p[0],                    # 日期
            _f(p[11]),               # 板块指数收盘
            _f(p[12]),               # 涨跌幅（已是百分数）
            _yi(p[1]), _f(p[6]),     # 主力 净额(亿元)/净占比(%)
            _yi(p[5]), _f(p[10]),    # 超大单
            _yi(p[4]), _f(p[9]),     # 大单
            _yi(p[3]), _f(p[8]),     # 中单
            _yi(p[2]), _f(p[7]),     # 小单
        ]))
    return "\n".join(lines)
