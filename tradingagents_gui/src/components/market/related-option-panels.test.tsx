/**
 * Tests for the Phase 16.03 panels:
 *   - RelatedTradePanel    (关联交易，个股 Tab)
 *   - OptionBillboardPanel (期权龙虎榜，市场 Tab)
 *
 * Each panel must render its structured rows (not the raw-markdown fallback)
 * when given parser-shaped data, and degrade to markdown when data is absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import RelatedTradePanel from "../astock/RelatedTradePanel";
import OptionBillboardPanel from "./OptionBillboardPanel";

describe("RelatedTradePanel", () => {
  const data = {
    items: [
      {
        code: "600519",
        name: "贵州茅台",
        related_party: "上海贵州茅台实业有限公司",
        relation: "兄弟公司",
        is_controller: "否",
        trade_way: "接受劳务",
        amount_wan: 5.7,
        currency: "人民币",
        start_date: "-",
        end_date: "2026-06-30",
        notice_date: "2026-08-15",
      },
    ],
    total: 1,
  };

  it("renders structured related-trade rows with a count", () => {
    const html = renderToStaticMarkup(
      <RelatedTradePanel data={data} rawMd="REL_RAW" ticker="600519" />,
    );
    expect(html).toContain("关联交易");
    expect(html).toContain("共 1 条");
    expect(html).toContain("上海贵州茅台实业有限公司");
    expect(html).toContain("兄弟公司");
    expect(html).toContain("接受劳务");
    expect(html).toContain("5.70");
    expect(html).not.toContain("REL_RAW");
  });

  it("degrades to markdown when no structured data", () => {
    const html = renderToStaticMarkup(<RelatedTradePanel rawMd="REL_RAW" />);
    expect(html).toContain("REL_RAW");
  });
});

describe("OptionBillboardPanel", () => {
  const data = {
    items: [
      {
        board: "认购持仓量",
        rank: 1,
        member: "招商证券",
        value: 22244,
        change: 717,
        net: 14132,
        ratio_pct: 10.17,
      },
      {
        board: "认沽交易量",
        rank: 1,
        member: "中信期货",
        value: 48858,
        change: -20945,
        net: null,
        ratio_pct: 11.83,
      },
    ],
    trade_date: "2026-09-30",
    total: 2,
  };

  it("renders both volume and position boards", () => {
    const html = renderToStaticMarkup(
      <OptionBillboardPanel data={data} rawMd="OPT_RAW" />,
    );
    expect(html).toContain("期权龙虎榜");
    expect(html).toContain("共 2 条");
    expect(html).toContain("认购持仓量");
    expect(html).toContain("认沽交易量");
    expect(html).toContain("招商证券");
    expect(html).toContain("中信期货");
    expect(html).toContain("10.17");
    expect(html).not.toContain("OPT_RAW");
  });

  it("degrades to markdown when no structured data", () => {
    const html = renderToStaticMarkup(<OptionBillboardPanel rawMd="OPT_RAW" />);
    expect(html).toContain("OPT_RAW");
  });
});
