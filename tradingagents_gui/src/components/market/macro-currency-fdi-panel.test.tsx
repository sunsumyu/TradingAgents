/**
 * Tests for the Phase 17.26 macro sections in MacroAnalysisPanel
 * (银行货币补充：本外币存款 + 外汇贷款；对外经济补充：外商直接投资).
 *
 * Must render the three new structured sections (not the raw fallback) when items
 * are present, and omit them when absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import MacroAnalysisPanel from "./MacroAnalysisPanel";

const baseData = {
  gdp: { trend: [] },
  categories: { categories: ["GDP", "银行货币"] },
} as unknown as Parameters<typeof MacroAnalysisPanel>[0]["data"];

describe("MacroAnalysisPanel 17.26 sections (deposit/loan/fdi)", () => {
  const forexDepositData = {
    view: "forex_deposit",
    scope: "本外币存款",
    total: 1,
    items: [
      {
        month: "2026-08",
        deposit: 12800.14,
        deposit_yoy_pct: -39.82,
        deposit_mom_pct: 687.83,
        deposit_balance: 3557702.7,
      },
    ],
  };
  const forexLoanData = {
    view: "forex_loan",
    scope: "外汇贷款",
    total: 1,
    items: [
      {
        month: "2026-08",
        loan: 33.0,
        loan_yoy_pct: 180.49,
        loan_mom_pct: 512.5,
        loan_balance: 5602.0,
      },
    ],
  };
  const fdiData = {
    view: "fdi",
    scope: "外商直接投资",
    total: 1,
    items: [
      { year: "2025", actual_foreign: 1046.6, actual_foreign_yoy_pct: -9.96 },
    ],
  };

  it("renders the deposit / loan / fdi sections (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <MacroAnalysisPanel
        data={baseData}
        rawMd="RAW_SHOULD_NOT_SHOW"
        forexDepositData={forexDepositData}
        forexLoanData={forexLoanData}
        fdiData={fdiData}
      />,
    );
    expect(html).toContain("本外币存款");
    expect(html).toContain("外汇贷款");
    expect(html).toContain("外商直接投资");
    expect(html).toContain("12800.14");
    expect(html).toContain("3557702.70");
    expect(html).toContain("5602.00");
    expect(html).toContain("1046.60");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("omits the sections when data is absent", () => {
    const html = renderToStaticMarkup(
      <MacroAnalysisPanel data={baseData} rawMd="" />,
    );
    expect(html).not.toContain("本外币存款");
    expect(html).not.toContain("外汇贷款");
    expect(html).not.toContain("外商直接投资");
  });
});
