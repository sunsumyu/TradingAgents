/**
 * Tests for the Phase 17.27 house-price section in MacroAnalysisPanel
 * (物价指数：70城住宅销售价格指数，东财 cjsj 口径，指数而非百分数).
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

describe("MacroAnalysisPanel 70城房价 section (Phase 17.27)", () => {
  const housePriceData = {
    view: "house_price",
    scope: "70城住宅销售价格指数",
    total: 2,
    items: [
      {
        month: "2026-08",
        city: "北京",
        new_house_yoy_index: 97.7,
        new_house_mom_index: 99.8,
        second_house_yoy_index: 96.5,
        second_house_mom_index: 99.9,
      },
      {
        month: "2026-08",
        city: "上海",
        new_house_yoy_index: 103.0,
        new_house_mom_index: 100.4,
        second_house_yoy_index: 99.2,
        second_house_mom_index: 100.3,
      },
    ],
  };

  it("renders the house-price section (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <MacroAnalysisPanel
        data={baseData}
        rawMd="RAW_SHOULD_NOT_SHOW"
        housePriceData={housePriceData}
      />,
    );
    expect(html).toContain("70城住宅销售价格指数");
    expect(html).toContain("北京");
    expect(html).toContain("97.70");
    expect(html).toContain("103.00");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("omits the section when data is absent", () => {
    const html = renderToStaticMarkup(
      <MacroAnalysisPanel data={baseData} rawMd="" />,
    );
    expect(html).not.toContain("70城住宅销售价格指数");
  });
});
