/**
 * Tests for the Phase 17.25 macro-index sections in MacroAnalysisPanel
 * (景气与价格指数：企业景气指数 + 消费者信心指数 + 企业商品价格指数，东财 cjsj 口径).
 *
 * Must render the three new structured sections (not the raw fallback) when items
 * are present, and omit them when absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import MacroAnalysisPanel from "./MacroAnalysisPanel";

const baseData = {
  gdp: { trend: [] },
  categories: { categories: ["GDP", "景气指数"] },
} as unknown as Parameters<typeof MacroAnalysisPanel>[0]["data"];

describe("MacroAnalysisPanel 景气与价格指数 sections (Phase 17.25)", () => {
  const boomIndexData = {
    view: "boom_index",
    scope: "企业景气指数",
    total: 1,
    items: [
      { quarter: "2026-Q2", boom_index: 109.5, boom_yoy_pct: 9.5, boom_mom_pct: 0.2 },
    ],
  };
  const confidenceData = {
    view: "consumer_confidence",
    scope: "消费者信心指数",
    total: 1,
    items: [
      {
        month: "2026-08",
        faith_index: 89.5,
        faith_yoy_pct: 0.34,
        faith_mom_pct: 0.34,
        astis_index: 88.4,
        astis_yoy_pct: 0.68,
        astis_mom_pct: 0.91,
        expect_index: 90.3,
        expect_yoy_pct: 0.22,
        expect_mom_pct: 0.0,
      },
    ],
  };
  const goodsIndexData = {
    view: "goods_index",
    scope: "企业商品价格指数",
    total: 1,
    items: [
      {
        month: "2026-08",
        goods_index: 102.7,
        goods_yoy_pct: 5.55,
        goods_mom_pct: 0.49,
        farm_index: 96.0,
        farm_yoy_pct: 4.8,
        farm_mom_pct: 0.63,
        mineral_index: 109.0,
        mineral_yoy_pct: 2.73,
        mineral_mom_pct: -1.27,
        energy_index: 105.7,
        energy_yoy_pct: 12.45,
        energy_mom_pct: 2.72,
      },
    ],
  };

  it("renders the boom / confidence / goods sections (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <MacroAnalysisPanel
        data={baseData}
        rawMd="RAW_SHOULD_NOT_SHOW"
        boomIndexData={boomIndexData}
        confidenceData={confidenceData}
        goodsIndexData={goodsIndexData}
      />,
    );
    expect(html).toContain("企业景气指数");
    expect(html).toContain("消费者信心指数");
    expect(html).toContain("企业商品价格指数");
    expect(html).toContain("109.50");
    expect(html).toContain("89.50");
    expect(html).toContain("102.70");
    expect(html).toContain("2026-Q2");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("omits the sections when data is absent", () => {
    const html = renderToStaticMarkup(
      <MacroAnalysisPanel data={baseData} rawMd="" />,
    );
    expect(html).not.toContain("企业景气指数");
    expect(html).not.toContain("消费者信心指数");
    expect(html).not.toContain("企业商品价格指数");
  });
});
