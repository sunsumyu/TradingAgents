/**
 * Tests for the Phase 17.18 IpoYieldPanel (打新收益率，市场页 Tab).
 *
 * Must render structured rows (not the raw-markdown fallback), show the
 * scope/date meta line, and degrade to markdown when the data is absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import IpoYieldPanel from "./IpoYieldPanel";

const noop = () => {};

describe("IpoYieldPanel", () => {
  const data = {
    view: "yield",
    scope: "收益率排行",
    trade_date: "2025-10-03",
    total: 1,
    items: [
      {
        code: "688797",
        name: "臻宝科技",
        issue_price: 44.56,
        latest_price: 241.6,
        online_lwr_pct: 0.0217,
        offline_ratio_pct: 0.0197,
        issue_shares: 3882.26,
        open_premium_pct: 905.39,
        first_day_pct: 1212.84,
        ipo_yield_pct: 1553.86,
        listing_date: "2026-06-24",
      },
    ],
  };

  it("renders the structured view (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <IpoYieldPanel
        data={data}
        rawMd="RAW_SHOULD_NOT_SHOW"
        order="yield"
        onOrderChange={noop}
      />,
    );
    expect(html).toContain("打新收益率");
    expect(html).toContain("收益率排行");
    expect(html).toContain("688797");
    expect(html).toContain("臻宝科技");
    expect(html).toContain("44.56");
    expect(html).toContain("1553.86");
    expect(html).toContain("2026-06-24");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("degrades to markdown when the data is absent", () => {
    const html = renderToStaticMarkup(
      <IpoYieldPanel rawMd="RAW_FALLBACK_MD" order="date" onOrderChange={noop} />,
    );
    expect(html).toContain("RAW_FALLBACK_MD");
  });
});
