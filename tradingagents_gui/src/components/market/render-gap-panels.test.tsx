/**
 * Tests for the render-gap closure panels (2026-09-29):
 *   - ConsensusEstimatePanel  (structured backend, previously no consumer)
 *   - FuturesPositionPanel    (三榜单 × 合约 nested ranking)
 *   - HkIpoPanel              (招股中 / 已上市 双分区)
 *   - ReferenceChangesPanel   (公司更名 / ST 变更)
 *
 * Each panel must render its structured rows (not the raw-markdown fallback)
 * when given parser-shaped data, and degrade to markdown when data is absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import ConsensusEstimatePanel from "../astock/ConsensusEstimatePanel";
import FuturesPositionPanel from "../market/FuturesPositionPanel";
import HkIpoPanel from "../market/HkIpoPanel";
import ReferenceChangesPanel from "../market/ReferenceChangesPanel";
import type { FeatureColumn } from "../../lib/types";

describe("ConsensusEstimatePanel", () => {
  const data = {
    items: [
      {
        code: "600519",
        name: "贵州茅台",
        rating_org_num: 43,
        rating_buy: 34,
        rating_add: 6,
        rating_neutral: 3,
        rating_reduce: 0,
        rating_sale: 0,
        aim_price_min: 1430,
        aim_price_max: 2030,
        year1: "2025A",
        eps1: 65.85,
        year2: "2026E",
        eps2: 67.25,
      },
    ],
    total: 1,
  };

  it("renders structured consensus rows", () => {
    const html = renderToStaticMarkup(
      <ConsensusEstimatePanel data={data} rawMd="RAW SHOULD NOT SHOW" ticker="600519" />,
    );
    expect(html).toContain("600519");
    expect(html).toContain("贵州茅台");
    expect(html).toContain("43");
    expect(html).toContain("1430.00");
    expect(html).toContain("2026E");
    expect(html).not.toContain("RAW SHOULD NOT SHOW");
  });

  it("degrades to markdown when no structured data", () => {
    const html = renderToStaticMarkup(<ConsensusEstimatePanel rawMd="RAW_MARKDOWN" />);
    expect(html).toContain("RAW_MARKDOWN");
  });
});

describe("FuturesPositionPanel", () => {
  const data = {
    variety: "IF",
    date: "2026-09-04",
    contracts: [
      {
        symbol: "IF2609",
        volume: {
          items: [{ rank: 1, member: "中信期货", value: 29843, change: 6043 }],
          total: { rank: null, member: "本日合计", value: 120000, change: -200 },
        },
        long: { items: [{ rank: 1, member: "国泰君安", value: 21000, change: 100 }], total: null },
        short: { items: [{ rank: 1, member: "华泰期货", value: 19000, change: -50 }], total: null },
      },
    ],
    total: 1,
  };

  it("renders each contract's three rankings", () => {
    const html = renderToStaticMarkup(<FuturesPositionPanel data={data} rawMd="" />);
    expect(html).toContain("IF2609");
    expect(html).toContain("成交量龙虎榜");
    expect(html).toContain("多头持仓龙虎榜");
    expect(html).toContain("空头持仓龙虎榜");
    expect(html).toContain("中信期货");
    expect(html).toContain("本日合计");
    expect(html).toContain("+6043");
  });

  it("degrades to markdown when no contracts", () => {
    const html = renderToStaticMarkup(<FuturesPositionPanel rawMd="FUT_RAW" />);
    expect(html).toContain("FUT_RAW");
  });
});

describe("HkIpoPanel", () => {
  const data = {
    subscribing: [
      {
        code: "01256",
        name: "奕斯伟",
        industry: "半导体",
        price_range: "1.48-1.59",
        lot_size: 2000,
        entry_fee: 3212.07,
        deadline: "2026-10-06",
        listing_date: "2026-10-10",
      },
    ],
    listed: [
      {
        listing_date: "2026-09-20",
        code: "09856",
        name: "纳真科技",
        offer_price: 12.5,
        oversubscription: 8.3,
      },
    ],
    total: 2,
  };

  it("renders both sections with HK 5-digit codes", () => {
    const html = renderToStaticMarkup(<HkIpoPanel data={data} rawMd="" />);
    expect(html).toContain("招股中");
    expect(html).toContain("近期已上市");
    expect(html).toContain("01256");
    expect(html).toContain("09856");
    expect(html).toContain("奕斯伟");
    expect(html).toContain("3212.07");
  });

  it("degrades to markdown when empty", () => {
    const html = renderToStaticMarkup(<HkIpoPanel rawMd="HK_RAW" />);
    expect(html).toContain("HK_RAW");
  });
});

describe("ReferenceChangesPanel", () => {
  const COLUMNS: FeatureColumn[] = [
    { key: "change_date", label: "变更日期", unit: "date", format: "date" },
    { key: "code", label: "证券代码", unit: "text", format: "text" },
    { key: "before", label: "变更前", unit: "text", format: "text" },
    { key: "after", label: "变更后", unit: "text", format: "text" },
  ];

  it("renders structured change rows with a count", () => {
    const html = renderToStaticMarkup(
      <ReferenceChangesPanel
        title="公司更名记录"
        accent="#2962FF"
        columns={COLUMNS}
        data={{
          items: [
            { change_date: "2026-09-28", code: "002001", before: "ST易联众", after: "易联众" },
          ],
          total: 53,
        }}
        rawMd=""
      />,
    );
    expect(html).toContain("公司更名记录");
    expect(html).toContain("共 1 条");
    expect(html).toContain("002001");
    expect(html).toContain("ST易联众");
  });
});
