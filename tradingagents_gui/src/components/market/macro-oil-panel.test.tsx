/**
 * Tests for the Phase 17.30 oil-price sections in MacroAnalysisPanel
 * (成品油价格：全国各省成品油零售价 + 成品油调价历史，东财 cjsj 口径).
 *
 * Must render the two new structured sections (not the raw fallback) when items
 * are present, and omit them when absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import MacroAnalysisPanel from "./MacroAnalysisPanel";

const baseData = {
  gdp: { trend: [] },
  categories: { categories: ["GDP", "能源生产"] },
} as unknown as Parameters<typeof MacroAnalysisPanel>[0]["data"];

describe("MacroAnalysisPanel 成品油 sections (Phase 17.30)", () => {
  const oilPriceData = {
    view: "oil_price",
    scope: "全国各省成品油零售价",
    total: 1,
    items: [
      {
        date: "2026-09-25",
        city: "安徽",
        gas89: 8.02,
        gas89_chg: 0.29,
        gas92: 8.55,
        gas92_chg: 0.31,
        gas95: 9.14,
        gas95_chg: 0.33,
        diesel0: 8.34,
        diesel0_chg: 0.33,
      },
    ],
  };
  const oilAdjustData = {
    view: "oil_adjust",
    scope: "成品油调价历史",
    total: 1,
    items: [
      {
        date: "2026-09-25",
        gasoline: 9960.0,
        gasoline_chg: 395.0,
        diesel: 8890.0,
        diesel_chg: 385.0,
      },
    ],
  };

  it("renders the oil-price and oil-adjust sections (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <MacroAnalysisPanel
        data={baseData}
        rawMd="RAW_SHOULD_NOT_SHOW"
        oilPriceData={oilPriceData}
        oilAdjustData={oilAdjustData}
      />,
    );
    expect(html).toContain("全国各省成品油零售价");
    expect(html).toContain("成品油调价历史");
    expect(html).toContain("安徽");
    expect(html).toContain("9960.00");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("omits the sections when data is absent", () => {
    const html = renderToStaticMarkup(
      <MacroAnalysisPanel data={baseData} rawMd="" />,
    );
    expect(html).not.toContain("全国各省成品油零售价");
    expect(html).not.toContain("成品油调价历史");
  });
});
