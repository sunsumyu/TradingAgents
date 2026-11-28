/**
 * Tests for the Phase 16.04 panels:
 *   - LendingDetailPanel (转融通个股出借明细，个股 Tab — 冻结历史)
 *   - LendingPanel       (转融通月度统计/费率 双子页签，市场 Tab)
 *
 * Each panel must render its structured rows (not the raw-markdown fallback)
 * when given parser-shaped data, and degrade to markdown when data is absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import LendingDetailPanel from "../astock/LendingDetailPanel";
import LendingPanel from "./LendingPanel";

describe("LendingDetailPanel", () => {
  const data = {
    items: [
      {
        code: "600519",
        name: "贵州茅台",
        trade_date: "2024-09-25",
        beg_balance_wan: 6.2,
        end_balance_wan: 6.2,
        balance_wan: 8673.8,
        close_price: 1399,
        change_pct: 1.92,
      },
    ],
    total: 1,
  };

  it("renders structured lending rows with the frozen-history notice", () => {
    const html = renderToStaticMarkup(
      <LendingDetailPanel data={data} rawMd="LEND_RAW" ticker="600519" />,
    );
    expect(html).toContain("转融通出借明细");
    expect(html).toContain("共 1 条");
    expect(html).toContain("2024-09-25");
    expect(html).toContain("8673.80");
    expect(html).toContain("2024-09-30 终止");
    expect(html).not.toContain("LEND_RAW");
  });

  it("degrades to markdown when no structured data", () => {
    const html = renderToStaticMarkup(<LendingDetailPanel rawMd="LEND_RAW" />);
    expect(html).toContain("LEND_RAW");
  });
});

describe("LendingPanel", () => {
  const monthly = {
    items: [
      {
        month: "202608",
        fin_trade_yi: 256.4,
        fin_return_yi: 225.8,
        fin_balance_yi: 1522.2,
        sl_balance_yi: 0,
        deposit_yi: 180.82,
        avg_deposit_ratio_pct: 11.78,
        low_deposit_ratio_pct: 5.03,
        sh_index: 3986.3,
      },
    ],
    total: 1,
  };
  const rate = {
    items: [
      {
        trade_date: "2026-09-30",
        rate3_pct: 3.5,
        rate7_pct: 3.6,
        rate14_pct: 3.7,
        rate28_pct: 3.8,
        rate182_pct: 4.0,
      },
    ],
    total: 1,
  };

  it("renders the monthly section by default (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <LendingPanel monthly={monthly} monthlyRawMd="LEND_M_RAW_SHOULD_NOT_SHOW" />,
    );
    expect(html).toContain("转融通");
    expect(html).toContain("202608");
    expect(html).toContain("1522.20");
    expect(html).toContain("11.78");
    expect(html).not.toContain("LEND_M_RAW_SHOULD_NOT_SHOW");
  });

  it("exposes both sub-tabs", () => {
    const html = renderToStaticMarkup(<LendingPanel monthly={monthly} rate={rate} />);
    expect(html).toContain("月度统计");
    expect(html).toContain("转融资费率");
  });

  it("degrades to markdown when no data", () => {
    const html = renderToStaticMarkup(<LendingPanel monthlyRawMd="LEND_M_RAW" />);
    expect(html).toContain("LEND_M_RAW");
  });
});
