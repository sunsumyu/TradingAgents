"""Tests for HK/US global quotes (global_quotes + /api/global-quotes router).

Pure-function tests run offline against synthetic rows / canned Tencent payloads;
the router test stubs the data layer so no network is touched.
"""

from __future__ import annotations

import json
import time

import pytest

from tradingagents.dataflows.a_stock import global_quotes as gq


def _row(code, name, price=10.0, chg_pct=1.0, amount=1.0, mcap=100.0, board="main", market="hk"):
    chg = round(price * chg_pct / 100, 4) if (price is not None and chg_pct is not None) else None
    return {
        "code": code,
        "name": name,
        "eng_name": "ENG",
        "board": board,
        "market": market,
        "currency": "HKD" if market == "hk" else "USD",
        "price": price,
        "last_close": price,
        "open": price,
        "high": price,
        "low": price,
        "volume": 1000,
        "chg": chg,
        "chg_pct": chg_pct,
        "amount": amount,
        "turnover_pct": 1.0 if market == "us" else None,
        "pe": 10.0,
        "amplitude": 1.0,
        "mcap_yi": mcap,
        "float_mcap_yi": mcap,
        "quote_time": "2026/11/13 16:08:22",
    }


ROWS = [
    _row("00700", "腾讯控股", price=386.6, chg_pct=-3.06, amount=122.5, mcap=35152.16, board="main", market="hk"),
    _row("00941", "中国移动", price=76.4, chg_pct=0.92, amount=15.2, mcap=16000.0, board="main", market="hk"),
    _row("08279", "亚博科技控股", price=1.22, chg_pct=0.0, amount=0.3, mcap=142.4, board="gem", market="hk"),
    _row("69999", "恒指牛D", price=0.67, chg_pct=-5.63, amount=8.0, mcap=10.0, board="cbbc", market="hk"),
    _row("AAPL", "苹果", price=356.27, chg_pct=0.39, amount=143.19, mcap=51741.49, board="nyse", market="us"),
    _row("NVDA", "英伟达", price=162.85, chg_pct=-2.01, amount=250.0, mcap=39246.85, board="nasdaq", market="us"),
    _row("BABA", "阿里巴巴", price=88.5, chg_pct=1.5, amount=60.0, mcap=21000.0, board="nyse", market="us"),
]


class TestFilterSortPage:
    def test_board_filter(self):
        out = gq.filter_sort_page(ROWS, board="main")
        assert out["total"] == 2
        assert {r["code"] for r in out["items"]} == {"00700", "00941"}

    def test_search_code_and_name(self):
        out = gq.filter_sort_page(ROWS, q="腾讯")
        assert out["total"] == 1 and out["items"][0]["code"] == "00700"
        out = gq.filter_sort_page(ROWS, q="aapl")
        assert out["total"] == 1 and out["items"][0]["code"] == "AAPL"

    def test_sort_missing_values_tail(self):
        rows = ROWS + [_row("X0", "无行情", price=None, chg_pct=None)]
        out = gq.filter_sort_page(rows, sort="chg_pct", order="asc")
        assert out["items"][-1]["code"] == "X0"
        assert out["items"][0]["chg_pct"] <= out["items"][1]["chg_pct"]

    def test_pagination_bounds(self):
        out = gq.filter_sort_page(ROWS, page=2, page_size=3)
        assert out["page"] == 2 and out["total"] == len(ROWS)
        assert len(out["items"]) == 3  # 7 行 / 每页 3 → 第 2 页恰 3 行

    def test_breadth(self):
        out = gq.filter_sort_page(ROWS, board="all")
        assert out["breadth"]["up"] == 3
        assert out["breadth"]["down"] == 3
        assert out["breadth"]["flat"] == 1


def _tencent_payload(market: str, code: str, name: str, price: str, last_close: str,
                     chg: str, chg_pct: str, amount: str, pe: str, mcap: str,
                     extra: str = "") -> str:
    """按实测下标构造腾讯行情行（占位字段填 x），避免手拼下标错位。"""
    vals = ["x"] * 47
    vals[0] = "200"
    vals[1] = name
    vals[2] = code
    vals[3] = price
    vals[4] = last_close
    vals[5] = last_close  # 开盘占位
    vals[6] = "1000000"
    vals[30] = "2026/11/13 16:08:22" if market == "hk" else "2026-11-13 16:00:01"
    vals[31] = chg
    vals[32] = chg_pct
    vals[33] = price
    vals[34] = price
    if market == "us":
        vals[35] = "USD"
    vals[37] = amount
    if market == "us":
        vals[38] = extra or "0.28"
    vals[39] = pe
    vals[43] = "1.43"
    vals[44] = mcap
    vals[45] = mcap
    vals[46] = "ENGNAME"
    body = "~".join(vals)
    var = f"v_r_hk{code}" if market == "hk" else f"v_us{code}"
    return f'{var}="{body}";'


class TestTencentParse:
    def test_hk_parse(self):
        # 实测 00700 关键字段（2026-11-13 收盘）
        payload = _tencent_payload(
            "hk", "00700", "腾讯控股", "386.600", "398.800",
            "-12.200", "-3.06", "12251162809.622", "14.12", "35152.1649",
        )
        row = gq._parse_quote("hk", payload)
        assert row is not None
        assert row["code"] == "00700"
        assert row["name"] == "腾讯控股"
        assert row["price"] == pytest.approx(386.6)
        assert row["chg"] == pytest.approx(-12.2)
        assert row["chg_pct"] == pytest.approx(-3.06)
        assert row["amount"] == pytest.approx(122.51162809622)  # 元 → 亿（122.51 亿港元）
        assert row["pe"] == pytest.approx(14.12)
        assert row["mcap_yi"] == pytest.approx(35152.1649)
        assert row["currency"] == "HKD"
        assert row["turnover_pct"] is None

    def test_us_parse(self):
        payload = _tencent_payload(
            "us", "AAPL.OQ", "苹果", "356.27", "354.88",
            "1.39", "0.39", "14318623506", "39.67", "51741.49",
        )
        row = gq._parse_quote("us", payload)
        assert row is not None
        assert row["code"] == "AAPL"  # .OQ 后缀剥离
        assert row["name"] == "苹果"
        assert row["chg_pct"] == pytest.approx(0.39)
        assert row["amount"] == pytest.approx(143.18623506)  # 元 → 亿
        assert row["turnover_pct"] == pytest.approx(0.28)
        assert row["currency"] == "USD"
        assert row["eng_name"] == "ENGNAME"

    def test_none_match(self):
        assert gq._parse_quote("hk", 'v_pv_none_match="1";') is None


class TestTtl:
    def test_board_constants(self):
        assert set(gq._BOARDS["hk"]) == {"main", "gem", "funds", "cbbc", "warrant"}
        assert set(gq._BOARDS["us"]) == {"nyse", "nasdaq", "amex"}
        assert gq._BOARD_ALL["hk"] == ("main", "gem", "funds", "cbbc", "warrant")

    def test_universe_wave_paging(self, monkeypatch, tmp_path):
        """波次并行翻页：整页续拉、短页止、去重合并（离线模拟 push2 分页）。"""
        monkeypatch.setattr(gq, "_UNIVERSE_CACHE_DIR", tmp_path)  # 隔离磁盘缓存

        pages = {
            1: [{"f12": f"C{i:03d}", "f14": f"N{i}"} for i in range(100)],   # 整页
            2: [{"f12": f"C{i:03d}", "f14": f"N{i}"} for i in range(100, 200)],  # 整页（含去重 C100..）
            3: [{"f12": f"C{i:03d}", "f14": f"N{i}"} for i in range(150, 210)],  # 与页 2 部分重叠
            4: [{"f12": "C999", "f14": "末页短行"}],                              # 短页 → 停
        }
        calls = []

        def fake_page(fs, page):
            calls.append(page)
            return pages.get(page, [])

        monkeypatch.setattr(gq, "_clist_page", fake_page)
        rows = gq._load_universe_cached("hk", "main")
        # 唯一代码 = 页1 100 + 页2 100 + 页3 新增 10（C200..C209）+ 页4 1 = 211
        assert len(rows) == 211
        codes = {r["code"] for r in rows}
        assert "C000" in codes and "C999" in codes
        # 页 1 整页 → 波次并行续拉页 2..31（一波 30 页）；页 4 短页 → 第一波后停
        assert 1 in calls and 2 in calls and 4 in calls
        assert max(calls) == 31  # 第一波边界（页 4 已短页，第二波不再发起）


class TestUniverseCachePreference:
    """缓存择优：完整覆盖 / 不完整不回退 / 全败保留（Phase 17.38）。"""

    def _mk_row(self, code):
        return {"code": code, "name": f"N{code}", "board": "main"}

    def test_fresh_worse_than_cached_keeps_cache(self, monkeypatch, tmp_path):
        """拒连期部分成功（页 1 整页 + 波次全空，不完整）不回退既有更全缓存（200 行）。"""
        monkeypatch.setattr(gq, "_UNIVERSE_CACHE_DIR", tmp_path)
        path = tmp_path / ".global_universe_hk_main.json"
        cached = [{"code": f"C{i:03d}", "name": "N", "board": "main"} for i in range(200)]
        path.write_text(json.dumps({"ts": time.time(), "rows": cached, "complete": True}), encoding="utf-8")
        monkeypatch.setattr(gq, "_clist_page", lambda fs, page: (
            [{"f12": f"X{i:03d}", "f14": "拒连期部分成功"} for i in range(100)] if page == 1 else []
        ))
        rows = gq._load_universe_cached("hk", "main")
        assert len(rows) == 200  # 保留缓存
        assert rows[0]["code"] == "C000"

    def test_fresh_empty_keeps_cache(self, monkeypatch, tmp_path):
        """全败（页 1 也空）保留缓存。"""
        monkeypatch.setattr(gq, "_UNIVERSE_CACHE_DIR", tmp_path)
        path = tmp_path / ".global_universe_hk_main.json"
        cached = [{"code": f"C{i:03d}", "name": "N", "board": "main"} for i in range(50)]
        path.write_text(json.dumps({"ts": time.time(), "rows": cached, "complete": True}), encoding="utf-8")
        monkeypatch.setattr(gq, "_clist_page", lambda fs, page: [])
        rows = gq._load_universe_cached("hk", "main")
        assert len(rows) == 50

    def test_fresh_partial_no_cache_caches_partial(self, monkeypatch, tmp_path):
        """首次部分成功 → 落 complete=False 缓存（2h TTL）。"""
        monkeypatch.setattr(gq, "_UNIVERSE_CACHE_DIR", tmp_path)
        monkeypatch.setattr(gq, "_clist_page", lambda fs, page: (
            [{"f12": f"P{i}", "f14": "N"} for i in range(100)] if page == 1 else []
        ))
        rows = gq._load_universe_cached("hk", "main")
        assert len(rows) == 100
        blob = json.loads((tmp_path / ".global_universe_hk_main.json").read_text(encoding="utf-8"))
        assert blob["complete"] is False

    def test_stale_partial_cache_expires_sooner(self, monkeypatch, tmp_path):
        """complete=False 缓存 2h 即过期重拉；complete=True 缓存 24h 有效。"""
        monkeypatch.setattr(gq, "_UNIVERSE_CACHE_DIR", tmp_path)
        path = tmp_path / ".global_universe_hk_main.json"
        rows = [{"code": "C1", "name": "N", "board": "main"}]
        path.write_text(json.dumps({"ts": time.time() - 3 * 3600, "rows": rows, "complete": False}), encoding="utf-8")
        monkeypatch.setattr(gq, "_clist_page", lambda fs, page: (
            [{"f12": "FRESH", "f14": "N"} for _ in range(100)] if page == 1 else []
        ))
        out = gq._load_universe_cached("hk", "main")
        assert out[0]["code"] == "FRESH"  # 2h 过期 → 重拉

    def test_force_refresh_ignores_cache(self, monkeypatch, tmp_path):
        """force → 删缓存重拉。"""
        monkeypatch.setattr(gq, "_UNIVERSE_CACHE_DIR", tmp_path)
        path = tmp_path / ".global_universe_hk_main.json"
        path.write_text(json.dumps({"ts": time.time(), "rows": [{"code": "OLD", "name": "N", "board": "main"}], "complete": True}), encoding="utf-8")
        monkeypatch.setattr(gq, "_clist_page", lambda fs, page: (
            [{"f12": "NEW", "f14": "N"} for _ in range(100)] if page == 1 else []
        ))
        out = gq._get_universe("hk", "main", force=True)
        assert out[0]["code"] == "NEW"


class TestInFlightDedup:
    """P1 评审修复：get_global_snapshot 并发请求去重（防惊群重复拉取）。"""

    def test_concurrent_calls_fetch_once(self, monkeypatch, tmp_path):
        import threading
        import time as _time

        monkeypatch.setattr(gq, "_UNIVERSE_CACHE_DIR", tmp_path)
        monkeypatch.setattr(gq, "_cache", {})
        monkeypatch.setattr(gq, "_inflight", {})
        monkeypatch.setattr(gq, "_is_trading_time", lambda m: False)

        calls = {"n": 0}
        lock = threading.Lock()

        def fake_fetch(market, codes):
            with lock:
                calls["n"] += 1
            _time.sleep(0.3)  # 模拟慢拉取，给第二个线程入场窗口
            return {c: {"name": "N", "code": c, "price": 1.0} for c in codes}

        monkeypatch.setattr(gq, "_fetch_quotes", fake_fetch)
        monkeypatch.setattr(gq, "_get_universe", lambda market, board, force=False: [
            {"code": "C1", "name": "A", "board": "main"} for _ in range(1)
        ])

        results: list = []

        def worker():
            results.append(gq.get_global_snapshot("hk", "main"))

        threads = [threading.Thread(target=worker) for _ in range(3)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=10)

        assert calls["n"] == 1  # 三个并发请求只拉一次
        assert len(results) == 3
        for rows, _as_of, _source in results:
            assert rows[0]["code"] == "C1"


class TestGlobalIndices:
    """Phase 17.39 — 全球指数（腾讯源，10 指数）。"""

    def test_parse_index_line(self):
        # 实测 usDJI（2026-11-17 美股盘中）
        vals = ["x"] * 40
        vals[0] = "200"
        vals[1] = "道琼斯"
        vals[2] = ".DJI"
        vals[3] = "51256.87"
        vals[4] = "51608.17"
        vals[30] = "2026-11-17 10:31:00"
        vals[31] = "-351.30"
        vals[32] = "-0.68"
        payload = 'v_usDJI="' + "~".join(vals) + '";'
        row = gq._parse_index_line(payload)
        assert row is not None
        assert row["code"] == "DJI"  # 前导点剥离
        assert row["name"] == "道琼斯"
        assert row["price"] == pytest.approx(51256.87)
        assert row["chg_pct"] == pytest.approx(-0.68)
        assert row["tencent_var"] == "usDJI"

    def test_parse_index_none_match(self):
        assert gq._parse_index_line('v_pv_none_match="1";') is None

    def test_index_registry(self):
        assert len(gq._GLOBAL_INDICES) == 10
        regions = {r for r, _, _ in gq._GLOBAL_INDICES}
        assert regions == {"cn", "hk", "us"}

    def test_get_global_indices(self, monkeypatch):
        """三族指数行解析 + region/currency 映射（monkeypatch 网络层）。"""
        monkeypatch.setattr(gq, "_indices_cache", {"rows": None, "ts": 0.0, "as_of": ""})

        def _idx_payload(var, name, code, price, last_close, chg, chg_pct, time_str, n=40):
            vals = ["x"] * n
            vals[0] = "200"
            vals[1] = name
            vals[2] = code
            vals[3] = price
            vals[4] = last_close
            vals[30] = time_str
            vals[31] = chg
            vals[32] = chg_pct
            return f'v_{var}="' + "~".join(vals) + '";'

        text = "\n".join([
            _idx_payload("sh000001", "上证指数", "000001", "3584.58", "3602.57", "-17.99", "-0.50", "20261117161427"),
            _idx_payload("hkHSI", "恒生指数", "HSI", "23508.170", "23753.840", "-245.670", "-1.03", "2026/11/17 18:31:13"),
            _idx_payload("usDJI", "道琼斯", ".DJI", "51256.87", "51608.17", "-351.30", "-0.68", "2026-11-17 10:31:00"),
            'v_pv_none_match="1";',
        ]) + "\n"

        from types import SimpleNamespace

        monkeypatch.setattr(gq.std_requests, "get", lambda url, **kw: SimpleNamespace(text=text))
        out = gq.get_global_indices()
        assert len(out["items"]) == 3
        assert out["source"] == "腾讯"
        by_code = {i["code"]: i for i in out["items"]}
        assert by_code["sh000001"]["region"] == "cn"
        assert by_code["sh000001"]["currency"] == "CNY"
        assert by_code["hkHSI"]["region"] == "hk"
        assert by_code["hkHSI"]["chg_pct"] == pytest.approx(-1.03)
        assert by_code["usDJI"]["region"] == "us"
        assert by_code["usDJI"]["currency"] == "USD"

    def test_router_indices_registered(self):
        from fastapi.testclient import TestClient

        from tradingagents_api.server import app

        client = TestClient(app)
        resp = client.get("/api/global-indices")
        assert resp.status_code == 200
        body = resp.json()
        assert len(body["items"]) == 10
        assert body["source"] == "腾讯"


class TestRouter:
    def test_invalid_market(self):
        from fastapi.testclient import TestClient

        from tradingagents_api.server import app

        client = TestClient(app)
        resp = client.get("/api/global-quotes", params={"market": "xx"})
        assert resp.status_code == 400

    def test_invalid_board(self):
        from fastapi.testclient import TestClient

        from tradingagents_api.server import app

        client = TestClient(app)
        resp = client.get("/api/global-quotes", params={"market": "hk", "board": "nyse"})
        assert resp.status_code == 400

    def test_ok_with_stub(self, monkeypatch):
        from fastapi.testclient import TestClient

        from tradingagents_api.server import app

        monkeypatch.setattr(
            gq,
            "query_global",
            lambda **kw: {
                "items": [ROWS[0]],
                "total": 1,
                "page": 1,
                "page_size": 100,
                "breadth": {"up": 0, "down": 1, "flat": 0},
                "as_of": "2026-11-15T14:00:00",
                "source": "腾讯",
                "market": "hk",
            },
        )
        client = TestClient(app)
        resp = client.get("/api/global-quotes", params={"market": "hk", "board": "main"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 1
        assert body["items"][0]["code"] == "00700"
        assert body["market"] == "hk"
