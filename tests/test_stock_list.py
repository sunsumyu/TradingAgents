"""Tests for the full-market stock list (market_quotes + /api/stock-list router).

Pure-function tests run offline against synthetic rows; the router test stubs
the data layer so no network / DB is touched.
"""

from __future__ import annotations

import pytest

from tradingagents.dataflows.a_stock import market_quotes as mq


def _row(code, name, price=10.0, change_pct=1.0, amount=1.0, mcap=100.0, pe=10.0):
    return {
        "code": code,
        "name": name,
        "price": price,
        "change": round(price * change_pct / 100, 4),
        "change_pct": change_pct,
        "open": price,
        "high": price,
        "low": price,
        "last_close": price,
        "volume": 1000,
        "amount": amount,
        "turnover_pct": 1.0,
        "pe_ttm": pe,
        "pb": 1.0,
        "amplitude": 1.0,
        "mcap_yi": mcap,
        "float_mcap_yi": mcap,
        "volume_ratio": 1.0,
        "limit_up": None,
        "limit_down": None,
        "market": mq.market_of(code),
        "board": mq.board_of(code),
    }


ROWS = [
    _row("600519", "贵州茅台", price=1300.0, change_pct=2.0, amount=50.0, mcap=16000.0, pe=20.0),
    _row("688111", "金山办公", price=300.0, change_pct=-1.5, amount=8.0, mcap=1400.0, pe=80.0),
    _row("300750", "宁德时代", price=270.0, change_pct=0.0, amount=80.0, mcap=12000.0, pe=15.0),
    _row("000001", "平安银行", price=11.5, change_pct=0.8, amount=30.0, mcap=2200.0, pe=5.0),
    _row("920001", "北交样本", price=20.0, change_pct=-3.0, amount=0.5, mcap=30.0, pe=None),
]


class TestClassification:
    def test_market_of(self):
        assert mq.market_of("600519") == "sh"
        assert mq.market_of("000001") == "sz"
        assert mq.market_of("300750") == "sz"
        assert mq.market_of("920001") == "bj"
        assert mq.market_of("830799") == "bj"

    def test_board_of(self):
        assert mq.board_of("600519") == "main"
        assert mq.board_of("000001") == "main"
        assert mq.board_of("688111") == "star"
        assert mq.board_of("300750") == "gem"
        assert mq.board_of("920001") == "bse"


class TestUniverseAndPrefix:
    def test_keep_universe_code(self):
        # 沪深 + 北交所
        assert mq._keep_universe_code("600519")
        assert mq._keep_universe_code("300750")
        assert mq._keep_universe_code("000001")
        assert mq._keep_universe_code("430047")   # 北交所
        assert mq._keep_universe_code("830799")   # 北交所
        assert mq._keep_universe_code("920001")   # 北交所新代码段
        # 排除：沪 B 900xxx、非 6 位、非数字
        assert not mq._keep_universe_code("900901")
        assert not mq._keep_universe_code("60051")
        assert not mq._keep_universe_code("ABC123")

    def test_tencent_prefix(self):
        assert mq._tencent_prefix("600519") == "sh"
        assert mq._tencent_prefix("000001") == "sz"
        assert mq._tencent_prefix("300750") == "sz"
        assert mq._tencent_prefix("920001") == "bj"
        assert mq._tencent_prefix("830799") == "bj"
        assert mq._tencent_prefix("430047") == "bj"


class TestFilterSortPage:
    def test_total_and_breadth(self):
        out = mq.filter_sort_page(ROWS, page_size=100)
        assert out["total"] == 5
        # 2 up (茅台 2.0, 平安 0.8), 2 down (金山 -1.5, 北交 -3.0), 1 flat (宁德 0.0)
        assert out["breadth"] == {"up": 2, "down": 2, "flat": 1}

    def test_market_filter(self):
        out = mq.filter_sort_page(ROWS, market="sh")
        # 600519 + 688111 (科创板属沪市)
        assert out["total"] == 2
        assert {r["code"] for r in out["items"]} == {"600519", "688111"}

    def test_board_filter(self):
        out = mq.filter_sort_page(ROWS, board="star")
        assert out["total"] == 1
        assert out["items"][0]["code"] == "688111"

    def test_query_by_code_and_name(self):
        assert mq.filter_sort_page(ROWS, q="茅台")["total"] == 1
        assert mq.filter_sort_page(ROWS, q="6005")["total"] == 1
        assert mq.filter_sort_page(ROWS, q="不存在")["total"] == 0

    def test_sort_desc_and_asc(self):
        desc = mq.filter_sort_page(ROWS, sort="change_pct", order="desc")
        assert [r["change_pct"] for r in desc["items"]] == [2.0, 0.8, 0.0, -1.5, -3.0]
        asc = mq.filter_sort_page(ROWS, sort="change_pct", order="asc")
        assert [r["change_pct"] for r in asc["items"]] == [-3.0, -1.5, 0.0, 0.8, 2.0]

    def test_sort_missing_values_last(self):
        desc = mq.filter_sort_page(ROWS, sort="pe_ttm", order="desc")
        # 北交 pe=None 必须排最后（即使 desc）
        assert desc["items"][-1]["code"] == "920001"
        asc = mq.filter_sort_page(ROWS, sort="pe_ttm", order="asc")
        assert asc["items"][-1]["code"] == "920001"

    def test_pagination(self):
        out = mq.filter_sort_page(ROWS, sort="code", order="asc", page=2, page_size=2)
        assert out["page"] == 2
        assert out["page_size"] == 2
        assert len(out["items"]) == 2
        # page1 = 000001,300750 ; page2 = 600519,688111
        assert [r["code"] for r in out["items"]] == ["600519", "688111"]

    def test_page_size_capped(self):
        out = mq.filter_sort_page(ROWS, page_size=99999)
        assert out["page_size"] == 500

    def test_invalid_sort_falls_back(self):
        out = mq.filter_sort_page(ROWS, sort="not_a_field")
        assert out["total"] == 5


class TestTencentParse:
    def test_parse_payload(self):
        raw = (
            'v_sh600519="1~贵州茅台~600519~1329.00~1312.97~1311.57~38502~21136~17365~'
            '1328.58~1~1328.50~1~1328.00~1~1327.99~2~1327.19~1~1329.00~54~1329.01~1~'
            '1329.09~1~1329.10~2~1329.18~7~~20261016161447~16.03~1.22~1329.88~1301.68~'
            '1329.00/38502/5075528306~38502~507553~0.31~20.40~~1329.88~1301.68~2.15~'
            '16613.58~16613.58~6.61~1444.27~1181.67~1.10~-59~1318.26~18.66~20.18~~";'
        )
        out = mq._parse_tencent_payload(raw)
        assert "600519" in out
        row = out["600519"]
        assert row["name"] == "贵州茅台"
        assert row["price"] == 1329.0
        assert row["change_pct"] == 1.22
        assert row["pe_ttm"] == 20.40
        assert row["pb"] == 6.61
        assert row["mcap_yi"] == 16613.58
        assert row["market"] == "sh"
        assert row["board"] == "main"

    def test_parse_skips_zero_price(self):
        raw = 'v_sz000001="1~测试~000001~0.00~10.0~10.0~1~1~1~'
        assert mq._parse_tencent_payload(raw) == {}


class TestRouter:
    def test_invalid_market(self):
        from fastapi.testclient import TestClient

        from tradingagents_api.server import app

        client = TestClient(app)
        resp = client.get("/api/stock-list", params={"market": "xx"})
        assert resp.status_code == 400

    def test_ok_with_stub(self, monkeypatch):
        from fastapi.testclient import TestClient

        from tradingagents_api.server import app

        monkeypatch.setattr(
            mq,
            "query_market",
            lambda **kw: {
                "items": [ROWS[0]],
                "total": 1,
                "page": 1,
                "page_size": 100,
                "breadth": {"up": 1, "down": 0, "flat": 0},
                "as_of": "2026-10-17T14:00:00",
                "source": "tencent",
            },
        )
        client = TestClient(app)
        resp = client.get("/api/stock-list")
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 1
        assert body["items"][0]["code"] == "600519"
        assert body["source"] == "tencent"
