/**
 * Tests for the Phase 17.20 机构调研明细 table on the 调研 Tab
 * (东财 RPT_ORG_SURVEY, rendered through the shared MarketTablePanel).
 *
 * Must render the structured detail rows (not the raw-markdown fallback) and
 * show the empty state when the items are absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import MarketTablePanel from "./MarketTablePanel";
import type { FeatureColumn } from "../../lib/types";

const ORG_SURVEY_COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "org", label: "调研机构", unit: "text", format: "text" },
  { key: "org_type", label: "机构类型", unit: "text", format: "text" },
  { key: "survey_date", label: "调研日期", unit: "date", format: "date" },
  { key: "notice_date", label: "公告日期", unit: "date", format: "date" },
  { key: "receive_way", label: "接待方式", unit: "text", format: "text" },
  { key: "receive_place", label: "接待地点", unit: "text", format: "text" },
];

describe("调研 Tab 机构调研明细 (Phase 17.20)", () => {
  const items = [
    {
      code: "601208",
      name: "东材科技",
      org: "投资者",
      org_type: "-",
      survey_date: "2026-09-30",
      notice_date: "2026-10-01",
      receive_way: "业绩说明会,视频录播结合网络文字互动",
      receive_place: "上海证券交易所上证路演中心",
    },
    {
      code: "300124",
      name: "汇川技术",
      org: "高观投资",
      org_type: "投资公司",
      survey_date: "2026-09-28",
      notice_date: "2026-09-30",
      receive_way: "特定对象调研,现场调研",
      receive_place: "深圳市龙华区观澜高新技术产业园",
    },
  ];

  it("renders the structured detail rows (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <MarketTablePanel
        rawMd="RAW_SHOULD_NOT_SHOW"
        tables={[
          {
            title: "机构调研明细（东财 RPT_ORG_SURVEY）",
            accent: "#AB47BC",
            items,
            columns: ORG_SURVEY_COLUMNS,
          },
        ]}
      />,
    );
    expect(html).toContain("机构调研明细");
    expect(html).toContain("601208");
    expect(html).toContain("东材科技");
    expect(html).toContain("投资者");
    expect(html).toContain("2026-09-30");
    expect(html).toContain("2026-10-01");
    expect(html).toContain("高观投资");
    expect(html).toContain("投资公司");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("shows the empty state when the items are absent", () => {
    const html = renderToStaticMarkup(
      <MarketTablePanel
        rawMd="RAW_FALLBACK_MD"
        tables={[
          {
            title: "机构调研明细（东财 RPT_ORG_SURVEY）",
            accent: "#AB47BC",
            items: [],
            columns: ORG_SURVEY_COLUMNS,
          },
        ]}
      />,
    );
    expect(html).toContain("机构调研明细");
    expect(html).toContain("暂无数据");
  });
});
