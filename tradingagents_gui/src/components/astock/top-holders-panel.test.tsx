/**
 * Tests for the Phase 17.37 TopHoldersPanel (十大股东，含限售).
 *
 * Renders the structured table when items are present, falls back to raw
 * markdown when absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import TopHoldersPanel from "./TopHoldersPanel";

const data = {
  view: "top_holders",
  scope: "十大股东",
  code: "600519",
  total: 2,
  items: [
    {
      date: "2026-09-30",
      rank: 1,
      holder_name: "中国贵州茅台酒厂(集团)有限责任公司",
      shares_type: "流通A股",
      hold_num: 681282935,
      hold_ratio_pct: 54.5,
      mkt_cap_yi: 8574.76,
      change: "不变",
    },
    {
      date: "2026-09-30",
      rank: 3,
      holder_name: "香港中央结算有限公司",
      shares_type: "流通A股",
      hold_num: 55263682,
      hold_ratio_pct: 4.42,
      mkt_cap_yi: 695.56,
      change: "1552026",
    },
  ],
};

describe("TopHoldersPanel (Phase 17.37)", () => {
  it("renders the structured table (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <TopHoldersPanel data={data} rawMd="RAW_SHOULD_NOT_SHOW" ticker="600519" />,
    );
    expect(html).toContain("十大股东（含限售）");
    expect(html).toContain("600519");
    expect(html).toContain("中国贵州茅台酒厂(集团)有限责任公司");
    expect(html).toContain("54.50");
    expect(html).toContain("8574.76");
    expect(html).toContain("香港中央结算有限公司");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("falls back to raw markdown when data is absent", () => {
    const html = renderToStaticMarkup(
      <TopHoldersPanel rawMd="# RAW_HOLDERS_FALLBACK" ticker="600519" />,
    );
    expect(html).toContain("RAW_HOLDERS_FALLBACK");
    expect(html).not.toContain("中国贵州茅台酒厂(集团)有限责任公司");
  });
});
