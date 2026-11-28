/**
 * Tests for the Phase 17.17 HolderNumRankPanel (股东户数排行，市场页 Tab).
 *
 * Must render structured rows (not the raw-markdown fallback), show the
 * scope meta line, and degrade to markdown when the data is absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import HolderNumRankPanel from "./HolderNumRankPanel";

const noop = () => {};

describe("HolderNumRankPanel", () => {
  const data = {
    view: "rank",
    scope: "筹码集中",
    trade_date: "2026-06-30",
    total: 1,
    items: [
      {
        code: "600519",
        name: "贵州茅台",
        holder_num: 296404,
        pre_holder_num: 243159,
        holder_change: 53245,
        chg_ratio_pct: 21.9,
        interval_pct: -16.31,
        avg_market_cap: 499.98,
        avg_hold_num: 0.42,
        total_market_cap: 14819.59,
        total_shares: 12.5,
        end_date: "2026-06-30",
        notice_date: "2026-08-26",
      },
    ],
  };

  it("renders the structured view (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <HolderNumRankPanel
        data={data}
        rawMd="RAW_SHOULD_NOT_SHOW"
        order="concentrate"
        onOrderChange={noop}
      />,
    );
    expect(html).toContain("股东户数排行");
    expect(html).toContain("筹码集中");
    expect(html).toContain("600519");
    expect(html).toContain("贵州茅台");
    expect(html).toContain("296404");
    expect(html).toContain("499.98");
    expect(html).toContain("14819.59");
    expect(html).toContain("2026-06-30");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("degrades to markdown when the data is absent", () => {
    const html = renderToStaticMarkup(
      <HolderNumRankPanel rawMd="RAW_FALLBACK_MD" order="most" onOrderChange={noop} />,
    );
    expect(html).toContain("RAW_FALLBACK_MD");
  });
});
