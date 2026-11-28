/**
 * FundDataPanel — 基金数据面板（对标通达信「基金数据」）。
 *
 * 四个子页签：
 *   - 发行列表（fund_purchase）：全部 / 发行中 / 将发行，结构化行渲染
 *   - 公告（fund_announcement）：定期报告 / 分红 / 人事三组（动态列，akshare 源列名透传）
 *   - 规模（fund_scale）：按类型规模统计（动态列）
 *   - 开放式基金（fund_open_info）：场外基金净值日榜（动态列）
 *
 * 发行列表沿用面板内置表格；其余三组列名来自数据源（中文列名透传），
 * 交给共享 FeatureDataTable（排序 / 分页 / markdown 降级内置）。
 */

import { useState } from "react";
import type { FundPurchaseData } from "../../lib/types";
import type { FeatureColumn } from "../../lib/types";
import { FeatureDataTable } from "../shared/GenericDataTable";
import MarkdownRenderer from "../shared/Markdown";

interface Props {
  data?: FundPurchaseData;
  rawMd: string;
  announcementData?: Record<string, unknown> | null;
  announcementRawMd?: string;
  scaleData?: Record<string, unknown> | null;
  scaleRawMd?: string;
  openInfoData?: Record<string, unknown> | null;
  openInfoRawMd?: string;
  /** 初始面板子页签（测试注入用；默认发行列表） */
  initialPanelTab?: PanelTab;
}

type FundTab = "all" | "issuing" | "upcoming";
type PanelTab = "purchase" | "announcement" | "scale" | "openinfo";

const PANEL_TABS: { key: PanelTab; label: string }[] = [
  { key: "purchase", label: "发行列表" },
  { key: "announcement", label: "公告" },
  { key: "scale", label: "规模" },
  { key: "openinfo", label: "开放式基金" },
];

const FUND_TABS: { key: FundTab; label: string }[] = [
  { key: "all", label: "全部" },
  { key: "issuing", label: "发行中" },
  { key: "upcoming", label: "将发行" },
];

/** 动态列：akshare 源列名（中文）透传为列定义，最多取前 14 列。 */
function dynamicColumns(items: Record<string, unknown>[], max = 14): FeatureColumn[] {
  const keys: string[] = [];
  for (const item of items.slice(0, 3)) {
    for (const k of Object.keys(item)) {
      if (!keys.includes(k)) keys.push(k);
    }
  }
  return keys.slice(0, max).map((k) => ({ key: k, label: k, unit: "text", format: "text" }));
}

/** 动态列表格：items 结构化渲染，空则降级 rawMd。 */
function DynamicFeatureTable({
  items,
  rawMd = "",
  emptyText,
}: {
  items: Record<string, unknown>[];
  rawMd?: string;
  emptyText: string;
}) {
  if (!items.length && rawMd) {
    return <MarkdownRenderer markdown={rawMd} className="p-3" />;
  }
  return (
    <FeatureDataTable
      columns={dynamicColumns(items)}
      data={{ items }}
      kind={items.length ? "table" : "raw"}
      rawMd={rawMd}
      emptyText={emptyText}
    />
  );
}

const ANNOUNCEMENT_SECTIONS: { key: string; title: string }[] = [
  { key: "reports", title: "基金定期报告" },
  { key: "dividends", title: "基金分红" },
  { key: "personnel", title: "基金人事" },
];

export default function FundDataPanel({
  data,
  rawMd,
  announcementData,
  announcementRawMd = "",
  scaleData,
  scaleRawMd = "",
  openInfoData,
  openInfoRawMd = "",
  initialPanelTab = "purchase",
}: Props) {
  const [panelTab, setPanelTab] = useState<PanelTab>(initialPanelTab);
  const [tab, setTab] = useState<FundTab>("all");

  const announcement = announcementData as Record<string, unknown> | null | undefined;
  const scaleItems = ((scaleData?.by_type ?? scaleData?.items ?? []) as Record<string, unknown>[]) ?? [];
  const openInfoItems = ((openInfoData?.items ?? []) as Record<string, unknown>[]) ?? [];

  return (
    <div className="h-full flex flex-col min-h-0 bg-[#0D1117]">
      {/* 面板级子页签 */}
      <div className="flex items-center gap-0 border-b border-[#1E222D] px-3 bg-[#131722] flex-shrink-0">
        {PANEL_TABS.map((t) => (
          <button
            key={t.key}
            onClick={() => setPanelTab(t.key)}
            className={`px-3 py-1.5 text-[11px] transition-colors ${
              panelTab === t.key
                ? "bg-[#2962FF] text-white rounded"
                : "text-[#787B86] hover:text-[#D1D4DC]"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {panelTab === "purchase" && (
        <PurchaseTable data={data} rawMd={rawMd} tab={tab} setTab={setTab} />
      )}

      {panelTab === "announcement" && (
        <div className="flex-1 min-h-0 overflow-y-auto">
          {ANNOUNCEMENT_SECTIONS.filter((s) => {
            const items = announcement?.[s.key] as Record<string, unknown>[] | undefined;
            return items && items.length > 0;
          }).length > 0 ? (
            ANNOUNCEMENT_SECTIONS.map((s) => {
              const items = (announcement?.[s.key] as Record<string, unknown>[] | undefined) ?? [];
              if (!items.length) return null;
              return (
                <div key={s.key} className="mb-2">
                  <div className="text-[12px] text-[#D1D4DC] font-medium px-3 pt-3 flex items-center gap-2">
                    <span className="w-1 h-3.5 rounded-full bg-[#2962FF]" />
                    {s.title}
                    <span className="text-[10px] text-[#4C525E] font-normal">共 {items.length} 条</span>
                  </div>
                  <div className="h-[260px]">
                    <DynamicFeatureTable items={items} emptyText="暂无数据" />
                  </div>
                </div>
              );
            })
          ) : announcementRawMd ? (
            <MarkdownRenderer markdown={announcementRawMd} className="p-3" />
          ) : (
            <div className="flex items-center justify-center h-full text-[#787B86] text-xs">加载中…</div>
          )}
        </div>
      )}

      {panelTab === "scale" && (
        <div className="flex-1 min-h-0 flex flex-col">
          <DynamicFeatureTable items={scaleItems} rawMd={scaleRawMd} emptyText="暂无基金规模数据" />
        </div>
      )}

      {panelTab === "openinfo" && (
        <div className="flex-1 min-h-0 flex flex-col">
          <DynamicFeatureTable items={openInfoItems} rawMd={openInfoRawMd} emptyText="暂无开放式基金数据" />
        </div>
      )}
    </div>
  );
}

/** 发行列表（原有结构化行渲染 + 状态过滤子页签）。 */
function PurchaseTable({
  data,
  rawMd,
  tab,
  setTab,
}: {
  data?: FundPurchaseData;
  rawMd: string;
  tab: FundTab;
  setTab: (t: FundTab) => void;
}) {
  if (data && data.items && data.items.length > 0) {
    const items = tab === "all" ? data.items : data[tab] ?? data.items;

    return (
      <div className="flex-1 min-h-0 flex flex-col">
        {/* Sub-tab bar */}
        <div className="flex items-center gap-0 px-3 bg-[#131722] flex-shrink-0">
          {FUND_TABS.map((t) => (
            <button
              key={t.key}
              onClick={() => setTab(t.key)}
              className={`px-3 py-1.5 text-[11px] transition-colors ${
                tab === t.key
                  ? "bg-[#26A69A] text-white rounded"
                  : "text-[#787B86] hover:text-[#D1D4DC]"
              }`}
            >
              {t.label}
            </button>
          ))}
          <span className="ml-auto text-[10px] text-[#4C525E] pr-2">
            共 {data.total ?? items.length} 只
          </span>
        </div>

        {/* Table */}
        <div className="flex-1 min-h-0 overflow-auto">
          <table className="w-full text-[11px] border-collapse">
            <thead className="sticky top-0 bg-[#131722] z-10">
              <tr className="border-b border-[#1E222D]">
                <th className="text-left px-2 py-1.5 text-[#4C525E] font-medium">基金代码</th>
                <th className="text-left px-2 py-1.5 text-[#4C525E] font-medium">基金简称</th>
                <th className="text-left px-2 py-1.5 text-[#4C525E] font-medium">基金类型</th>
                <th className="text-right px-2 py-1.5 text-[#4C525E] font-medium">最新净值</th>
                <th className="text-center px-2 py-1.5 text-[#4C525E] font-medium">申购</th>
                <th className="text-center px-2 py-1.5 text-[#4C525E] font-medium">赎回</th>
                <th className="text-left px-2 py-1.5 text-[#4C525E] font-medium">下一开放日</th>
                <th className="text-right px-2 py-1.5 text-[#4C525E] font-medium">手续费</th>
              </tr>
            </thead>
            <tbody>
              {items.slice(0, 100).map((item: any, i: number) => {
                const subStatus = item.subscribe_status ?? item.申购状态 ?? "";
                const redStatus = item.redeem_status ?? item.赎回状态 ?? "";
                const isPaused = subStatus.includes("暂停") || redStatus.includes("暂停");
                return (
                  <tr
                    key={item.code ?? item.基金代码 ?? i}
                    className={`border-b border-[#1E222D]/40 hover:bg-[#2A2E39]/50 ${
                      isPaused ? "opacity-60" : ""
                    }`}
                  >
                    <td className="px-2 py-1 font-mono text-[#2962FF]">{item.code ?? item.基金代码 ?? ""}</td>
                    <td className="px-2 py-1 text-[#D1D4DC] truncate max-w-[180px]" title={item.name ?? item.基金简称 ?? ""}>{item.name ?? item.基金简称 ?? ""}</td>
                    <td className="px-2 py-1 text-[#787B86]">{item.type ?? item.基金类型 ?? ""}</td>
                    <td className="px-2 py-1 text-right tabular-nums text-[#D1D4DC]">{item.nav ?? item["最新净值/万份收益"] ?? "--"}</td>
                    <td className="px-2 py-1 text-center text-[10px]">
                      <span className={subStatus.includes("开放") ? "text-[#26A69A]" : subStatus.includes("暂停") ? "text-[#F23645]" : "text-[#787B86]"}>
                        {subStatus || "--"}
                      </span>
                    </td>
                    <td className="px-2 py-1 text-center text-[10px]">
                      <span className={redStatus.includes("开放") ? "text-[#26A69A]" : redStatus.includes("暂停") ? "text-[#F23645]" : "text-[#787B86]"}>
                        {redStatus || "--"}
                      </span>
                    </td>
                    <td className="px-2 py-1 text-[#787B86]">{item.next_open ?? item.下一开放日 ?? "--"}</td>
                    <td className="px-2 py-1 text-right tabular-nums text-[#D1D4DC]">{item.fee_rate ?? item.手续费 ?? "--"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        {/* Footer */}
        {data.timestamp && (
          <div className="text-[10px] text-[#4C525E] px-3 py-1 border-t border-[#1E222D] flex-shrink-0">
            {data.timestamp}
          </div>
        )}
      </div>
    );
  }

  // Fallback to markdown
  if (rawMd) {
    return <MarkdownRenderer markdown={rawMd} className="p-3" />;
  }

  return (
    <div className="flex items-center justify-center h-full text-[#787B86] text-xs">
      加载中…
    </div>
  );
}
