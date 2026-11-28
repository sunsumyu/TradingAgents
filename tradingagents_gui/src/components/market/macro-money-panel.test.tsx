/**
 * Tests for the Phase 17.19 macro-money sections in MacroAnalysisPanel
 * (银行货币：存款准备金率历次调整 + 新增人民币贷款，东财央行口径).
 *
 * Must render the two new structured sections (not the raw fallback) when
 * items are present, and omit them when absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import MacroAnalysisPanel from "./MacroAnalysisPanel";

const baseData = {
  gdp: { trend: [] },
  categories: { categories: ["GDP", "银行货币"] },
} as unknown as Parameters<typeof MacroAnalysisPanel>[0]["data"];

describe("MacroAnalysisPanel 银行货币 sections (Phase 17.19)", () => {
  const rrrData = {
    view: "rrr",
    scope: "存款准备金率",
    total: 1,
    items: [
      {
        publish_date: "2025-05-07",
        effective_date: "2025-05-15",
        large_before: 9.5,
        large_after: 9.0,
        large_change: -0.5,
        small_before: 6.5,
        small_after: 6.0,
        small_change: -0.5,
      },
    ],
  };
  const creditData = {
    view: "credit",
    scope: "新增人民币贷款",
    total: 1,
    items: [
      {
        month: "2026-08",
        loan: 552,
        yoy_pct: -91.17,
        mom_pct: 109.36,
        accumulate: 102261,
        accumulate_yoy_pct: -20.92,
      },
    ],
  };

  it("renders the RRR and credit sections (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <MacroAnalysisPanel
        data={baseData}
        rawMd="RAW_SHOULD_NOT_SHOW"
        rrrData={rrrData}
        creditData={creditData}
      />,
    );
    expect(html).toContain("存款准备金率历次调整");
    expect(html).toContain("新增人民币贷款");
    expect(html).toContain("2025-05-07");
    expect(html).toContain("2025-05-15");
    expect(html).toContain("9.50");
    expect(html).toContain("2026-08");
    expect(html).toContain("102261");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("omits both sections when data is absent", () => {
    const html = renderToStaticMarkup(
      <MacroAnalysisPanel data={baseData} rawMd="" />,
    );
    expect(html).not.toContain("存款准备金率历次调整");
    expect(html).not.toContain("银行货币（新增人民币贷款");
  });
});
