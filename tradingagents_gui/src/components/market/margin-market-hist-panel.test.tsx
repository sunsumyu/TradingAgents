/**
 * Tests for the Phase 17.36 MarginMarketHistPanel (融资融券·市场历史).
 *
 * Renders the structured table when items are present, falls back to raw
 * markdown when absent, and exposes the 沪证/深证 market selector.
 */

import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { renderToStaticMarkup } from "react-dom/server";
import MarginMarketHistPanel from "./MarginMarketHistPanel";

const data = {
  view: "margin_market_hist",
  scope: "融资融券市场历史",
  market: "sh",
  total: 1,
  items: [
    {
      date: "2026-11-13",
      rz_ye: 1169263907994.0,
      rz_buy: 73820243959.0,
      rz_repay: 82492029916.0,
      rz_net: -8671785957.0,
      rq_vol: 3280877896,
      rq_ye: 18956484180.0,
      rq_sell_vol: 131775250,
      rzrq_ye: 1188220392174.0,
      rz_pct: 2.04,
      index_close: 3634.35,
      index_chg_pct: -0.59,
    },
  ],
};

describe("MarginMarketHistPanel (Phase 17.36)", () => {
  it("renders the structured table (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <MarginMarketHistPanel
        data={data}
        rawMd="RAW_SHOULD_NOT_SHOW"
        market="sh"
        onMarketChange={() => {}}
      />,
    );
    expect(html).toContain("市场历史");
    expect(html).toContain("2026-11-13");
    expect(html).toContain("1169263907994");
    expect(html).toContain("3634.35");
    expect(html).toContain("深证数据滞后一交易日为常态");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("falls back to raw markdown when data is absent", () => {
    const html = renderToStaticMarkup(
      <MarginMarketHistPanel
        rawMd="# RAW_MARGIN_HIST_FALLBACK"
        market="sh"
        onMarketChange={() => {}}
      />,
    );
    expect(html).toContain("RAW_MARGIN_HIST_FALLBACK");
    expect(html).not.toContain("1169263907994");
  });

  it("fires market change via the selector", () => {
    const onMarketChange = vi.fn();
    render(
      <MarginMarketHistPanel
        data={data}
        market="sh"
        onMarketChange={onMarketChange}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "深证" }));
    expect(onMarketChange).toHaveBeenCalledWith("sz");
  });
});
