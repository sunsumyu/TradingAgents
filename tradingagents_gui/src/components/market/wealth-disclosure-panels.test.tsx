/**
 * Tests for the Phase 16.02 panels:
 *   - WealthPanel     (委托理财 明细/年度统计 双子页签，市场「理财」Tab)
 *   - DisclosurePanel (财报预约披露，个股 Tab)
 *
 * Each panel must render its structured rows (not the raw-markdown fallback)
 * when given parser-shaped data, and degrade to markdown when data is absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import WealthPanel from "./WealthPanel";
import DisclosurePanel from "../astock/DisclosurePanel";

describe("WealthPanel", () => {
  const detail = {
    items: [
      {
        code: "603190",
        name: "亚通精工",
        client: "烟台亚通精工机械股份有限公司",
        product: "招商银行智汇系列区间累积30天结构性存款",
        amount_wan: 4000,
        progress: "实施中",
        source_funds: "募集资金",
        relation: "公司本身",
        notice_date: "2026-10-01",
      },
    ],
    total: 1,
  };
  const stat = {
    items: [
      {
        code: "600998",
        name: "九州通",
        year: "2025",
        amount_wan: 2949042.2,
        income_wan: null,
        count: 53,
        net_profit_wan: 225486.39,
        net_assets_wan: 3686768.51,
        amount_ratio_pct: 79.99,
        income_ratio_pct: null,
        industry: "医药商业",
      },
    ],
    year: "2025",
    total: 1,
  };

  it("renders the detail section by default (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <WealthPanel mgmt={detail} mgmtRawMd="WEALTH_RAW_SHOULD_NOT_SHOW" />,
    );
    expect(html).toContain("委托理财");
    expect(html).toContain("603190");
    expect(html).toContain("亚通精工");
    expect(html).toContain("4000.00");
    expect(html).not.toContain("WEALTH_RAW_SHOULD_NOT_SHOW");
  });

  it("exposes both sub-tabs", () => {
    const html = renderToStaticMarkup(<WealthPanel mgmt={detail} stat={stat} />);
    expect(html).toContain("明细");
    expect(html).toContain("年度统计");
  });

  it("degrades to markdown when no data", () => {
    const html = renderToStaticMarkup(<WealthPanel mgmtRawMd="WEALTH_RAW" />);
    expect(html).toContain("WEALTH_RAW");
  });
});

describe("DisclosurePanel", () => {
  const data = {
    items: [
      {
        code: "600519",
        name: "贵州茅台",
        report_type: "2026年 三季报",
        report_date: "2026-09-30",
        first_appoint_date: "2026-10-31",
        appoint_date: "2026-10-31",
        actual_date: "-",
        residual_days: 30,
        state: "未披露",
      },
    ],
    total: 1,
  };

  it("renders structured appointment rows with a count", () => {
    const html = renderToStaticMarkup(
      <DisclosurePanel data={data} rawMd="DISC_RAW" ticker="600519" />,
    );
    expect(html).toContain("财报预约披露");
    expect(html).toContain("共 1 期");
    expect(html).toContain("2026年 三季报");
    expect(html).toContain("2026-10-31");
    expect(html).toContain("未披露");
    expect(html).not.toContain("DISC_RAW");
  });

  it("degrades to markdown when no structured data", () => {
    const html = renderToStaticMarkup(<DisclosurePanel rawMd="DISC_RAW" />);
    expect(html).toContain("DISC_RAW");
  });
});
