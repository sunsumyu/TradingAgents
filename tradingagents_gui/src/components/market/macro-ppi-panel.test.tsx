/**
 * Tests for the Phase 17.34 PPI section in MacroAnalysisPanel
 * (物价指数：工业生产者出厂价格指数，东财 cjsj 口径，指数 + 同比百分数).
 *
 * Must render the new structured section (not the raw fallback) when items are
 * present, and omit it when absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import MacroAnalysisPanel from "./MacroAnalysisPanel";

const baseData = {
  gdp: { trend: [] },
  categories: { categories: ["GDP", "物价指数"] },
} as unknown as Parameters<typeof MacroAnalysisPanel>[0]["data"];

describe("MacroAnalysisPanel PPI section (Phase 17.34)", () => {
  const ppiData = {
    view: "macro_ppi",
    scope: "工业生产者出厂价格指数",
    total: 2,
    items: [
      {
        month: "2026-10",
        ppi_index: 105.7,
        ppi_yoy_pct: 5.7,
        ppi_accumulate_index: 102.7,
      },
      {
        month: "2026-09",
        ppi_index: 105.0,
        ppi_yoy_pct: 5.0,
        ppi_accumulate_index: 102.3,
      },
    ],
  };

  it("renders the PPI section (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <MacroAnalysisPanel data={baseData} rawMd="RAW_SHOULD_NOT_SHOW" ppiData={ppiData} />,
    );
    expect(html).toContain("工业生产者出厂价格指数 PPI");
    expect(html).toContain("2026-10");
    expect(html).toContain("105.70");
    expect(html).toContain("5.70");
    expect(html).toContain("102.70");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("omits the section when data is absent", () => {
    const html = renderToStaticMarkup(
      <MacroAnalysisPanel data={baseData} rawMd="" />,
    );
    expect(html).not.toContain("工业生产者出厂价格指数");
  });
});
