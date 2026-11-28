/**
 * Tests for the Phase 15.02 panels:
 *   - RefinancePanel      (增发 / 配股 双子页签)
 *   - ValuationPanel      (估值分析，个股 Tab)
 *   - ExecutiveHoldPanel  (高管持股，个股 Tab)
 *
 * Each panel must render its structured rows (not the raw-markdown fallback)
 * when given parser-shaped data, and degrade to markdown when data is absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import RefinancePanel from "./RefinancePanel";
import ValuationPanel from "../astock/ValuationPanel";
import ExecutiveHoldPanel from "../astock/ExecutiveHoldPanel";

describe("RefinancePanel", () => {
  const seo = {
    items: [
      {
        code: "603014",
        name: "威高血净",
        seo_type: "定向增发",
        issue_num_wan: 27704.47,
        issue_price: 30.72,
        total_raise_yi: 85.11,
        net_raise_yi: 85.11,
        issue_way: "网下定价发行",
        issue_date: "2026-09-15",
        listing_date: "2026-09-22",
      },
    ],
    total: 1,
  };
  const rights = {
    items: [
      {
        code: "300176",
        name: "鸿特科技",
        correcode: "380176",
        placing_ratio: 4,
        issue_price: 3.36,
        issue_num_wan: 14417.31,
        total_raise_yi: 4.84,
        net_raise_yi: 4.76,
        equity_record_date: "2026-08-12",
        pay_start_date: "2026-08-13",
        pay_end_date: "2026-08-19",
        listing_date: "2026-09-02",
        ex_dividend_date: "2026-08-21",
      },
    ],
    total: 1,
  };

  it("renders the SEO section by default (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <RefinancePanel seo={seo} seoRawMd="SEO_RAW_SHOULD_NOT_SHOW" />,
    );
    expect(html).toContain("再融资");
    expect(html).toContain("603014");
    expect(html).toContain("威高血净");
    expect(html).toContain("定向增发");
    expect(html).toContain("85.11");
    expect(html).not.toContain("SEO_RAW_SHOULD_NOT_SHOW");
  });

  it("exposes both sub-tabs", () => {
    const html = renderToStaticMarkup(<RefinancePanel seo={seo} rights={rights} />);
    expect(html).toContain("增发");
    expect(html).toContain("配股");
  });

  it("degrades to markdown when no data", () => {
    const html = renderToStaticMarkup(<RefinancePanel seoRawMd="SEO_RAW" />);
    expect(html).toContain("SEO_RAW");
  });
});

describe("ValuationPanel", () => {
  const data = {
    items: [
      {
        trade_date: "2026-09-29",
        close_price: 1235.58,
        change_pct: -0.67,
        total_mktcap_yi: 15445.76,
        float_mktcap_yi: 15445.76,
        total_shares_yi: 12.5,
        float_shares_yi: 12.5,
        pe_ttm: 18.97,
        pe_lar: 18.76,
        pb_mrq: 6.15,
        pcf_ttm: 12.97,
        ps_ttm: 8.92,
        peg: -4.58,
      },
    ],
    total: 1,
  };

  it("renders structured valuation rows with a count", () => {
    const html = renderToStaticMarkup(
      <ValuationPanel data={data} rawMd="VAL_RAW" ticker="600519" />,
    );
    expect(html).toContain("估值分析");
    expect(html).toContain("共 1 条");
    expect(html).toContain("2026-09-29");
    expect(html).toContain("1235.58");
    expect(html).toContain("18.97");
    expect(html).not.toContain("VAL_RAW");
  });

  it("degrades to markdown when no structured data", () => {
    const html = renderToStaticMarkup(<ValuationPanel rawMd="VAL_RAW" />);
    expect(html).toContain("VAL_RAW");
  });
});

describe("ExecutiveHoldPanel", () => {
  const data = {
    items: [
      {
        code: "600519",
        name: "贵州茅台",
        change_date: "2018-09-26",
        person_name: "万波",
        position_name: "高级管理人员",
        relation: "本人",
        change_shares_wan: -0.07,
        avg_price: 725.92,
        change_amount_wan: -50.81,
        change_ratio_pct: 0.0,
        hold_after_wan: 0.0,
        change_reason: "二级市场买卖",
      },
    ],
    total: 1,
  };

  it("renders structured executive rows with a count", () => {
    const html = renderToStaticMarkup(
      <ExecutiveHoldPanel data={data} rawMd="EXEC_RAW" ticker="600519" />,
    );
    expect(html).toContain("高管持股");
    expect(html).toContain("共 1 条");
    expect(html).toContain("万波");
    expect(html).toContain("高级管理人员");
    expect(html).toContain("725.92");
    expect(html).not.toContain("EXEC_RAW");
  });

  it("degrades to markdown when no structured data", () => {
    const html = renderToStaticMarkup(<ExecutiveHoldPanel rawMd="EXEC_RAW" />);
    expect(html).toContain("EXEC_RAW");
  });
});
