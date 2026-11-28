/**
 * FundDataPanel 测试 — 四个子页签（发行列表 / 公告 / 规模 / 开放式基金）。
 *
 * 发行列表沿用面板内置结构化行；公告/规模/开放式基金为 akshare 动态中文列，
 * 断言动态列名透传与 raw markdown 降级。
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import FundDataPanel from "./FundDataPanel";
import type { FundPurchaseData } from "../../lib/types";

describe("FundDataPanel", () => {
  const purchaseData = {
    items: [
      {
        code: "012414",
        name: "华安汽车产业混合A",
        type: "混合型",
        nav: 1.05,
        subscribe_status: "开放申购",
        redeem_status: "开放赎回",
        next_open: "2026-11-13",
        fee_rate: 0.15,
      },
    ],
    all: [],
    issuing: [],
    upcoming: [],
    total: 1,
    timestamp: "2026-11-12 09:30",
  } as unknown as FundPurchaseData;

  it("renders the purchase list with sub-tabs by default", () => {
    const html = renderToStaticMarkup(
      <FundDataPanel data={purchaseData} rawMd="" />,
    );
    expect(html).toContain("发行列表");
    expect(html).toContain("公告");
    expect(html).toContain("规模");
    expect(html).toContain("开放式基金");
    expect(html).toContain("012414");
    expect(html).toContain("华安汽车产业混合A");
    expect(html).toContain("开放申购");
  });

  it("degrades purchase list to markdown when no data", () => {
    const html = renderToStaticMarkup(<FundDataPanel rawMd="PURCHASE_RAW" />);
    expect(html).toContain("PURCHASE_RAW");
  });

  it("renders announcement sections with dynamic Chinese columns", () => {
    const html = renderToStaticMarkup(
      <FundDataPanel
        rawMd=""
        initialPanelTab="announcement"
        announcementData={{
          reports: [{ 基金代码: "000001", 公告标题: "2026年第3季度报告" }],
          dividends: [{ 基金代码: "000002", 分红方案: "每10份派1.20元" }],
        }}
        announcementRawMd="ANNOUNCE_RAW"
      />,
    );
    expect(html).toContain("基金定期报告");
    expect(html).toContain("基金分红");
    expect(html).toContain("2026年第3季度报告");
    expect(html).toContain("每10份派1.20元");
    // 有结构化数据的分区不降级 raw（其他空分区整体降级时不出现）
    expect(html).not.toContain("ANNOUNCE_RAW");
  });

  it("degrades announcement to markdown when all sections empty", () => {
    const html = renderToStaticMarkup(
      <FundDataPanel
        rawMd=""
        initialPanelTab="announcement"
        announcementData={{}}
        announcementRawMd="ANNOUNCE_RAW"
      />,
    );
    expect(html).toContain("ANNOUNCE_RAW");
  });

  it("renders scale stats with dynamic columns", () => {
    const html = renderToStaticMarkup(
      <FundDataPanel
        rawMd=""
        initialPanelTab="scale"
        scaleData={{ by_type: [{ 类型: "股票型", "规模(亿元)": "32000.50" }], timestamp: "2026-11-12" }}
      />,
    );
    expect(html).toContain("股票型");
    expect(html).toContain("规模(亿元)");
    expect(html).toContain("32000.50");
  });

  it("renders open fund info rows", () => {
    const html = renderToStaticMarkup(
      <FundDataPanel
        rawMd=""
        initialPanelTab="openinfo"
        openInfoData={{ items: [{ 基金代码: "110022", 单位净值: "3.4520" }], total: 1 }}
      />,
    );
    expect(html).toContain("110022");
    expect(html).toContain("3.4520");
  });
});
