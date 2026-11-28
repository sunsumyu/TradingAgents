/**
 * Tests for the Phase 17.11 HsgtFlowPanel (沪深港通，市场页 Tab).
 *
 * Must render structured rows (not the raw-markdown fallback) for each of the
 * three views, show the scope/date meta line, and degrade to markdown when the
 * data is absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import HsgtFlowPanel from "./HsgtFlowPanel";

const noop = () => {};

describe("HsgtFlowPanel", () => {
  const historyData = {
    view: "history",
    scope: "北向资金",
    trade_date: "2026-09-30",
    total: 1,
    items: [
      {
        trade_date: "2026-09-30",
        net_buy: null,
        buy_amt: null,
        sell_amt: null,
        accum_net_buy: null,
        deal_amt: 2079.42,
        lead_stock: "善水科技",
        lead_change_pct: 20.01,
        index_close: 3842.19,
        index_change_pct: 0.31,
        hold_cap: null,
      },
    ],
  };

  const top10Data = {
    view: "top10",
    scope: "沪股通",
    trade_date: "2026-09-30",
    total: 1,
    items: [
      {
        rank: 1,
        code: "603259",
        name: "药明康德",
        close: 167.34,
        change_pct: 4.16,
        net_buy: null,
        buy_amt: null,
        sell_amt: null,
        deal_amt: 23.72,
        mutual_ratio: 31.87,
        turnover: 1.82,
      },
    ],
  };

  const netbuyData = {
    view: "netbuy",
    scope: "日",
    trade_date: "2024-08-16",
    total: 1,
    items: [
      {
        trade_date: "2024-08-16",
        net_buy: -67.75,
        hgt_net_buy: -25.68,
        sgt_net_buy: -42.07,
        index_price: 2879.43,
      },
    ],
  };

  it("renders the history view (structured, no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <HsgtFlowPanel
        data={historyData}
        rawMd="RAW_SHOULD_NOT_SHOW"
        view="history"
        channel="north"
        period="d"
        onViewChange={noop}
        onChannelChange={noop}
        onPeriodChange={noop}
      />,
    );
    expect(html).toContain("沪深港通");
    expect(html).toContain("北向资金");
    expect(html).toContain("2026-09-30");
    expect(html).toContain("2079.42");
    expect(html).toContain("善水科技");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("renders the top10 view", () => {
    const html = renderToStaticMarkup(
      <HsgtFlowPanel
        data={top10Data}
        rawMd=""
        view="top10"
        channel="hgt"
        period="d"
        onViewChange={noop}
        onChannelChange={noop}
        onPeriodChange={noop}
      />,
    );
    expect(html).toContain("603259");
    expect(html).toContain("药明康德");
    expect(html).toContain("31.87");
  });

  it("renders the netbuy view", () => {
    const html = renderToStaticMarkup(
      <HsgtFlowPanel
        data={netbuyData}
        rawMd=""
        view="netbuy"
        channel="north"
        period="d"
        onViewChange={noop}
        onChannelChange={noop}
        onPeriodChange={noop}
      />,
    );
    expect(html).toContain("2024-08-16");
    expect(html).toContain("-67.75");
    expect(html).toContain("2879.43");
  });

  it("degrades to markdown when the data is absent", () => {
    const html = renderToStaticMarkup(
      <HsgtFlowPanel
        rawMd="RAW_FALLBACK_MD"
        view="history"
        channel="north"
        period="d"
        onViewChange={noop}
        onChannelChange={noop}
        onPeriodChange={noop}
      />,
    );
    expect(html).toContain("RAW_FALLBACK_MD");
  });
});
