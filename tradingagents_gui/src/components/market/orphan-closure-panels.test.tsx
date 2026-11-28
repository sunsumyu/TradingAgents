/**
 * Tests for the Phase 15.03 orphan-closure panels:
 *   - InsiderChangePanel  (市场「增减持」Tab — 交易所重要股东增减持)
 *   - MacroOverviewPanel  (宏观 Tab 顶部速览条 — GDP/CPI/景气指数最新读数)
 *
 * Each panel must render its structured rows (not the raw-markdown fallback)
 * when given parser-shaped data, and degrade to markdown when data is absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import InsiderChangePanel from "./InsiderChangePanel";
import MacroOverviewPanel from "./MacroOverviewPanel";

describe("InsiderChangePanel", () => {
  const data = {
    items: [
      {
        notice_date: "2026-09-26",
        code: "600519",
        name: "贵州茅台",
        person: "张三",
        position: "高级管理人员",
        direction: "增持",
        change_shares: 0.7,
        avg_price: 1450.0,
        hold_after: 1.2,
        reason: "二级市场买卖",
      },
    ],
    total: 1,
  };

  it("renders structured insider rows with a count", () => {
    const html = renderToStaticMarkup(
      <InsiderChangePanel data={data} rawMd="INSIDER_RAW_SHOULD_NOT_SHOW" />,
    );
    expect(html).toContain("重要股东增减持");
    expect(html).toContain("共 1 条");
    expect(html).toContain("600519");
    expect(html).toContain("张三");
    expect(html).toContain("高级管理人员");
    expect(html).toContain("增持");
    expect(html).toContain("1450.00");
    expect(html).toContain("0.70");
    expect(html).not.toContain("INSIDER_RAW_SHOULD_NOT_SHOW");
  });

  it("degrades to markdown when no structured data", () => {
    const html = renderToStaticMarkup(<InsiderChangePanel rawMd="INSIDER_RAW" />);
    expect(html).toContain("INSIDER_RAW");
  });
});

describe("MacroOverviewPanel", () => {
  const data = {
    items: [
      { metric: "GDP累计(亿元)", value: 695704, period: "2026年第1-2季度" },
      { metric: "GDP同比%", value: 4.7, period: "2026年第1-2季度" },
      { metric: "CPI最新读数%", value: 0.3, period: "2026-08-01" },
      { metric: "企业景气指数", value: 109.5, period: "2026年第2季度" },
    ],
    total: 4,
  };

  it("renders the four latest macro readings", () => {
    const html = renderToStaticMarkup(
      <MacroOverviewPanel data={data} rawMd="MACRO_RAW_SHOULD_NOT_SHOW" />,
    );
    expect(html).toContain("宏观速览");
    expect(html).toContain("共 4 项");
    expect(html).toContain("GDP累计(亿元)");
    expect(html).toContain("2026年第1-2季度");
    expect(html).toContain("企业景气指数");
    expect(html).not.toContain("MACRO_RAW_SHOULD_NOT_SHOW");
  });

  it("degrades to markdown when no structured data", () => {
    const html = renderToStaticMarkup(<MacroOverviewPanel rawMd="MACRO_RAW" />);
    expect(html).toContain("MACRO_RAW");
  });
});
