/**
 * Tests for the Phase 17.23 macro-external sections in MacroAnalysisPanel
 * (对外经济：海关进出口 + 外汇黄金储备，东财央行口径).
 *
 * Must render the two new structured sections (not the raw fallback) when items
 * are present, and omit them when absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import MacroAnalysisPanel from "./MacroAnalysisPanel";

const baseData = {
  gdp: { trend: [] },
  categories: { categories: ["GDP", "银行货币"] },
} as unknown as Parameters<typeof MacroAnalysisPanel>[0]["data"];

describe("MacroAnalysisPanel 对外经济 sections (Phase 17.23)", () => {
  const customsData = {
    view: "customs",
    scope: "海关进出口",
    total: 1,
    items: [
      {
        month: "2026-08",
        export: 4014.41,
        export_yoy_pct: 25.0,
        export_mom_pct: 0.91,
        import: 2823.56,
        import_yoy_pct: 28.2,
        import_mom_pct: -1.04,
        export_accumulate: 29238.39,
        export_accumulate_yoy_pct: 19.3,
        import_accumulate: 21183.33,
        import_accumulate_yoy_pct: 27.0,
      },
    ],
  };
  const reservesData = {
    view: "reserves",
    scope: "外汇和黄金储备",
    total: 1,
    items: [
      {
        month: "2026-08",
        forex: 34383.25,
        forex_yoy_pct: 3.5,
        forex_mom_pct: 0.57,
        gold: 3500.8,
        gold_yoy_pct: 37.91,
        gold_mom_pct: 14.27,
      },
    ],
  };

  it("renders the customs and reserves sections (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <MacroAnalysisPanel
        data={baseData}
        rawMd="RAW_SHOULD_NOT_SHOW"
        customsData={customsData}
        reservesData={reservesData}
      />,
    );
    expect(html).toContain("海关进出口");
    expect(html).toContain("外汇和黄金储备");
    expect(html).toContain("4014.41");
    expect(html).toContain("29238.39");
    expect(html).toContain("34383.25");
    expect(html).toContain("3500.80");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("omits the sections when data is absent", () => {
    const html = renderToStaticMarkup(
      <MacroAnalysisPanel data={baseData} rawMd="" />,
    );
    expect(html).not.toContain("海关进出口");
    expect(html).not.toContain("外汇和黄金储备");
  });
});
