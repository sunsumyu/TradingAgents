/**
 * Tests for the Phase 17.07 StockCommentPanel (千股千评，市场页 Tab + 个股页 Tab).
 *
 * Must render structured rows (not the raw-markdown fallback), show the
 * row count, and degrade to markdown when the data is absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import StockCommentPanel from "./StockCommentPanel";

describe("StockCommentPanel", () => {
  const data = {
    total: 5199,
    items: [
      {
        code: "603259",
        name: "药明康德",
        close_price: 167.34,
        change_pct: 4.16,
        turnover_pct: 1.82,
        pe_dynamic: 22.92,
        prime_cost: 165.55,
        org_participate_pct: 48.95,
        total_score: 82.95,
        rank: 1,
        rank_up: 98,
        focus: 82.8,
      },
    ],
  };

  it("renders structured rows by default (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <StockCommentPanel data={data} rawMd="RAW_SHOULD_NOT_SHOW" />,
    );
    expect(html).toContain("千股千评");
    expect(html).toContain("共 5199 只");
    expect(html).toContain("603259");
    expect(html).toContain("药明康德");
    expect(html).toContain("167.34");
    expect(html).toContain("82.95");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("degrades to markdown when the data is absent", () => {
    const html = renderToStaticMarkup(<StockCommentPanel rawMd="RAW_FALLBACK_MD" />);
    expect(html).toContain("RAW_FALLBACK_MD");
  });
});
