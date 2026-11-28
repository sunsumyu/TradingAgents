/**
 * Tests for the Phase 16.01 EventsPanel (公司大事):
 *   - 重大合同 (major_contract) / 并购重组 (mna_activity) 双子页签
 *
 * Must render structured rows (not the raw-markdown fallback) when given
 * parser-shaped data, and degrade to markdown when data is absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import EventsPanel from "./EventsPanel";

describe("EventsPanel", () => {
  const contract = {
    items: [
      {
        code: "300209",
        name: "行云科技",
        contract_type: "销售合同",
        contract_name: "销售合同",
        counterparty: "VF客户",
        counterparty_rel: "无关联关系",
        signatory: "深圳市行云控股有限责任公司",
        signatory_rel: "全资子公司",
        amount_yi: 2.39,
        notice_date: "2026-09-30",
      },
    ],
    total: 1,
  };
  const mna = {
    items: [
      {
        code: "002727",
        name: "一心堂",
        target_asset: "春城慧谷小区门店",
        target_party: "马贵琼",
        acquirer: "一心堂药业集团股份有限公司",
        object_type: "资产",
        amount_wan: 523.66,
        progress: "实施完成",
        transfer_method: "协议转让",
        first_notice_date: "2025-07-26",
        notice_date: "2026-04-17",
      },
    ],
    total: 1,
  };

  it("renders the contract section by default (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <EventsPanel contract={contract} contractRawMd="CONTRACT_RAW_SHOULD_NOT_SHOW" />,
    );
    expect(html).toContain("公司大事");
    expect(html).toContain("300209");
    expect(html).toContain("行云科技");
    expect(html).toContain("VF客户");
    expect(html).toContain("2.39");
    expect(html).not.toContain("CONTRACT_RAW_SHOULD_NOT_SHOW");
  });

  it("exposes both sub-tabs", () => {
    const html = renderToStaticMarkup(<EventsPanel contract={contract} mna={mna} />);
    expect(html).toContain("重大合同");
    expect(html).toContain("并购重组");
  });

  it("degrades to markdown when no data", () => {
    // 默认页签为「重大合同」，无结构化数据时应渲染其 raw markdown
    const html = renderToStaticMarkup(<EventsPanel contractRawMd="CONTRACT_RAW" />);
    expect(html).toContain("CONTRACT_RAW");
  });
});
