/**
 * Tests for the Phase 17.28 macro-rates sections in MacroAnalysisPanel
 * (利率体系：LPR 报价与贷款基准利率 + 中美国债收益率，东财 cjsj 口径).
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

describe("MacroAnalysisPanel 利率 sections (Phase 17.28)", () => {
  const lprData = {
    view: "lpr",
    scope: "LPR报价与贷款基准利率",
    total: 1,
    items: [
      {
        date: "2026-09-20",
        lpr_1y: 3.0,
        lpr_5y: 3.5,
        base_rate_1y: 4.35,
        base_rate_5y: 4.9,
      },
    ],
  };
  const treasuryYieldData = {
    view: "treasury_yield",
    scope: "中美国债收益率",
    total: 1,
    items: [
      {
        date: "2026-10-02",
        cn_2y: null,
        cn_5y: null,
        cn_10y: null,
        cn_30y: null,
        cn_10y_2y: null,
        us_2y: 4.83,
        us_5y: 5.06,
        us_10y: 5.28,
        us_30y: 5.63,
        us_10y_2y: 0.45,
      },
    ],
  };

  it("renders the LPR and treasury-yield sections (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <MacroAnalysisPanel
        data={baseData}
        rawMd="RAW_SHOULD_NOT_SHOW"
        lprData={lprData}
        treasuryYieldData={treasuryYieldData}
      />,
    );
    expect(html).toContain("LPR 报价与贷款基准利率");
    expect(html).toContain("中美国债收益率");
    expect(html).toContain("3.00%");
    expect(html).toContain("5.28%");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("omits the sections when data is absent", () => {
    const html = renderToStaticMarkup(
      <MacroAnalysisPanel data={baseData} rawMd="" />,
    );
    expect(html).not.toContain("LPR 报价与贷款基准利率");
    expect(html).not.toContain("中美国债收益率");
  });
});
