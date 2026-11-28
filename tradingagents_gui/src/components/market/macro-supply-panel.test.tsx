/**
 * Tests for the Phase 17.21 macro-supply section in MacroAnalysisPanel
 * (银行货币：货币供应量 M2/M1/M0 月度，东财央行口径).
 *
 * Must render the new structured section (not the raw fallback) when items are
 * present, and omit it when absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import MacroAnalysisPanel from "./MacroAnalysisPanel";

const baseData = {
  gdp: { trend: [] },
  categories: { categories: ["GDP", "银行货币"] },
} as unknown as Parameters<typeof MacroAnalysisPanel>[0]["data"];

describe("MacroAnalysisPanel 货币供应量 section (Phase 17.21)", () => {
  const supplyData = {
    view: "supply",
    scope: "货币供应量",
    total: 1,
    items: [
      {
        month: "2026-08",
        m2: 3568083.6,
        m2_yoy_pct: 7.5,
        m2_mom_pct: 0.37,
        m1: 1157741.43,
        m1_yoy_pct: 4.1,
        m1_mom_pct: 0.27,
        m0: 148311.98,
        m0_yoy_pct: 11.2,
        m0_mom_pct: 0.07,
      },
    ],
  };

  it("renders the supply section (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <MacroAnalysisPanel
        data={baseData}
        rawMd="RAW_SHOULD_NOT_SHOW"
        supplyData={supplyData}
      />,
    );
    expect(html).toContain("货币供应量");
    expect(html).toContain("2026-08");
    expect(html).toContain("3568083.60");
    expect(html).toContain("1157741.43");
    expect(html).toContain("148311.98");
    expect(html).toContain("7.50");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("omits the section when data is absent", () => {
    const html = renderToStaticMarkup(
      <MacroAnalysisPanel data={baseData} rawMd="" />,
    );
    expect(html).not.toContain("货币供应量");
  });
});
