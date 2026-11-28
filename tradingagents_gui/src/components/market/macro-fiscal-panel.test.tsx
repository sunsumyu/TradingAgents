/**
 * Tests for the Phase 17.24 macro-fiscal sections in MacroAnalysisPanel
 * (财政收支：财政收入 + 全国税收收入，东财财政部口径).
 *
 * Must render the two new structured sections (not the raw fallback) when items
 * are present, and omit them when absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import MacroAnalysisPanel from "./MacroAnalysisPanel";

const baseData = {
  gdp: { trend: [] },
  categories: { categories: ["GDP", "财政收支"] },
} as unknown as Parameters<typeof MacroAnalysisPanel>[0]["data"];

describe("MacroAnalysisPanel 财政收支 sections (Phase 17.24)", () => {
  const fiscalIncomeData = {
    view: "fiscal_income",
    scope: "财政收入",
    total: 1,
    items: [
      {
        month: "2026-08",
        income: 12937,
        income_yoy_pct: 4.68,
        income_mom_pct: -42.88,
        income_accumulate: 156633,
        income_accumulate_yoy_pct: 5.7,
      },
    ],
  };
  const taxData = {
    view: "tax",
    scope: "全国税收收入",
    total: 1,
    items: [
      {
        quarter: "2026-Q2",
        tax_income: 97865,
        tax_income_yoy_pct: 5.3,
        tax_income_mom_pct: 1.76,
      },
    ],
  };

  it("renders the fiscal income and tax sections (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <MacroAnalysisPanel
        data={baseData}
        rawMd="RAW_SHOULD_NOT_SHOW"
        fiscalIncomeData={fiscalIncomeData}
        taxData={taxData}
      />,
    );
    expect(html).toContain("财政收入");
    expect(html).toContain("全国税收收入");
    expect(html).toContain("12937.00");
    expect(html).toContain("156633.00");
    expect(html).toContain("97865.00");
    expect(html).toContain("2026-Q2");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("omits the sections when data is absent", () => {
    const html = renderToStaticMarkup(
      <MacroAnalysisPanel data={baseData} rawMd="" />,
    );
    expect(html).not.toContain("财政收入");
    expect(html).not.toContain("全国税收收入");
  });
});
