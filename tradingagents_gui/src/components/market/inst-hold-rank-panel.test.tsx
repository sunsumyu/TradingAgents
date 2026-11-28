/**
 * Tests for the Phase 17.15 InstHoldRankPanel (机构持仓股，市场页 Tab).
 *
 * Must render structured rows (not the raw-markdown fallback), show the
 * scope/date meta line, and degrade to markdown when the data is absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import InstHoldRankPanel from "./InstHoldRankPanel";

const noop = () => {};

describe("InstHoldRankPanel", () => {
  const data = {
    view: "inst",
    scope: "基金",
    trade_date: "2026-06-30",
    total: 1,
    items: [
      {
        code: "300308",
        name: "中际旭创",
        org_count: 3578,
        shares: 21473.26,
        hold_value: 2727.1,
        free_ratio_pct: 19.35,
        total_ratio_pct: 19.25,
        hold_change: "减仓",
        change_shares: -1587.77,
        change_ratio_pct: -6.89,
      },
    ],
  };

  it("renders the structured view (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <InstHoldRankPanel
        data={data}
        rawMd="RAW_SHOULD_NOT_SHOW"
        orgType="fund"
        onOrgTypeChange={noop}
      />,
    );
    expect(html).toContain("机构持仓股");
    expect(html).toContain("基金");
    expect(html).toContain("2026-06-30");
    expect(html).toContain("300308");
    expect(html).toContain("中际旭创");
    expect(html).toContain("2727.10");
    expect(html).toContain("减仓");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("degrades to markdown when the data is absent", () => {
    const html = renderToStaticMarkup(
      <InstHoldRankPanel
        rawMd="RAW_FALLBACK_MD"
        orgType="fund"
        onOrgTypeChange={noop}
      />,
    );
    expect(html).toContain("RAW_FALLBACK_MD");
  });
});
