/**
 * Tests for the Phase 17.22 macro-economy sections in MacroAnalysisPanel
 * (消费/工业/投资：社零 + 工业增加值 + 城镇固定资产投资，东财央行口径).
 *
 * Must render the three new structured sections (not the raw fallback) when
 * items are present, and omit them when absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import MacroAnalysisPanel from "./MacroAnalysisPanel";

const baseData = {
  gdp: { trend: [] },
  categories: { categories: ["GDP", "银行货币"] },
} as unknown as Parameters<typeof MacroAnalysisPanel>[0]["data"];

describe("MacroAnalysisPanel 增长与需求 sections (Phase 17.22)", () => {
  const retailData = {
    view: "retail",
    scope: "社会消费品零售总额",
    total: 1,
    items: [
      {
        month: "2026-08",
        retail: 39824.4,
        retail_yoy_pct: 0.4,
        retail_mom_pct: 2.06,
        retail_accumulate: 327568.8,
        retail_accumulate_yoy_pct: 1.1,
      },
    ],
  };
  const industrialData = {
    view: "industrial",
    scope: "工业增加值增长",
    total: 1,
    items: [{ month: "2026-08", yoy_pct: 5.2, accumulate_pct: 5.3 }],
  };
  const investmentData = {
    view: "investment",
    scope: "城镇固定资产投资",
    total: 1,
    items: [
      {
        month: "2026-08",
        invest: 32764,
        invest_yoy_pct: -13.51,
        invest_mom_pct: -3.52,
        invest_accumulate: 293092,
      },
    ],
  };

  it("renders the retail/industrial/investment sections (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <MacroAnalysisPanel
        data={baseData}
        rawMd="RAW_SHOULD_NOT_SHOW"
        retailData={retailData}
        industrialData={industrialData}
        investmentData={investmentData}
      />,
    );
    expect(html).toContain("社会消费品零售总额");
    expect(html).toContain("规模以上工业增加值增长");
    expect(html).toContain("城镇固定资产投资");
    expect(html).toContain("39824.40");
    expect(html).toContain("327568.80");
    expect(html).toContain("5.20");
    expect(html).toContain("32764.00");
    expect(html).toContain("293092.00");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("omits the sections when data is absent", () => {
    const html = renderToStaticMarkup(
      <MacroAnalysisPanel data={baseData} rawMd="" />,
    );
    expect(html).not.toContain("社会消费品零售总额");
    expect(html).not.toContain("规模以上工业增加值增长");
    expect(html).not.toContain("城镇固定资产投资");
  });
});
