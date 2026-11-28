"""Unit tests for the Deep Module refactor of northbound_flow.py.

Tests:
1. `format_northbound_markdown`: Markdown rendering parity and error notes.
2. `get_northbound_flow_structured`: dual-track execution with stubbed HTTP response.
3. `run_astock_feature("northbound_flow")`: API dispatch integration without regex parsing.
"""

from unittest.mock import MagicMock
import pytest

from tradingagents.dataflows.a_stock.northbound_flow import (
    format_northbound_markdown,
    get_northbound_flow,
    get_northbound_flow_structured,
)
from tradingagents_api.astock_features import (
    AstockFeatureRequest,
    run_astock_feature,
    _parse_northbound,
)


class TestFormatNorthboundMarkdown:
    """Test pure domain formatting."""

    def test_format_realtime_and_history(self):
        ticks = [("14:50", "-5.20", "120.30"), ("15:00", "-9.28", "379.75")]
        history = [("2026-08-12", -5.12, 120.35), ("2026-08-13", -8.44, 95.20)]
        md = format_northbound_markdown(
            curr_date="2026-08-26",
            hgt_close=-9.28,
            sgt_close=379.75,
            got_realtime=True,
            realtime_ticks=ticks,
            history=history,
            include_history=True,
        )

        assert "# Northbound Capital Flow (2026-08-26)" in md
        assert "Close: HGT(沪股通)=-9.28亿 SGT(深股通)=379.75亿" in md
        assert "2026-08-12 | -5.12 | 120.35 | 115.23" in md

        # Verify parity with _parse_northbound
        parsed = _parse_northbound(md, "000001", "2026-08-26", {})
        assert parsed["hgt_net_inflow"] == pytest.approx(-9.28)
        assert parsed["sgt_net_inflow"] == pytest.approx(379.75)
        assert len(parsed["history"]) == 2
        assert parsed["history"][0]["date"] == "2026-08-12"
        assert parsed["history"][0]["hgt"] == pytest.approx(-5.12)


class TestNorthboundDualTrackIntegration:
    """Test API dispatch with dual-track output."""

    def test_run_astock_feature_uses_structured_dual_track(self, monkeypatch):
        from tradingagents.dataflows.a_stock import northbound_flow

        # Stub sina_client.get
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "time": ["09:30", "15:00"],
            "hgt": ["10.5", "25.8"],
            "sgt": ["5.2", "15.4"],
        }
        monkeypatch.setattr(northbound_flow.sina_client, "get", lambda *args, **kwargs: mock_resp)
        monkeypatch.setattr(northbound_flow, "_load_northbound_history", lambda n: [("2026-08-25", 20.0, 10.0)])
        monkeypatch.setattr(northbound_flow, "_save_northbound_snapshot", lambda *args: None)

        req = AstockFeatureRequest(
            feature="northbound_flow",
            ticker="000001",
            date="2026-08-26",
            params={"include_history": True},
        )
        resp = run_astock_feature(req)
        assert resp.feature == "northbound_flow"
        assert resp.data["hgt_net_inflow"] == pytest.approx(25.8)
        assert resp.data["sgt_net_inflow"] == pytest.approx(15.4)
        assert len(resp.data["history"]) == 1
        assert resp.data["history"][0]["date"] == "2026-08-25"
        assert "# Northbound Capital Flow (2026-08-26)" in resp.raw_md
