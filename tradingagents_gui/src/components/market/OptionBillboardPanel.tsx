/**
 * OptionBillboardPanel — 期权龙虎榜/关联交易面板（Phase 16.03）。
 *
 * 期权龙虎榜来自东财 RPT_IF_BILLBOARD_TD（ETF 期权会员榜单长表：认购/认沽 ×
 * 交易量/持仓量 四榜，交易量榜为卖出量、持仓量榜为持买仓量，占比百分数）；
 * 关联交易来自东财 RPT_RELATED_PARTY（Phase 16.03）。
 * 经 `FeatureDataTable` 渲染（排序 / 分页 / raw 降级内置）。
 */

import { useState } from "react";
import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

interface Props {
  data?: Record<string, unknown> | null;
  rawMd?: string;
  relatedTradeData?: Record<string, unknown> | null;
  relatedTradeRawMd?: string;
  loading?: boolean;
}

const COLUMNS: FeatureColumn[] = [
  { key: "board", label: "榜单", unit: "text", format: "text" },
  { key: "rank", label: "排名", unit: "count", format: "int" },
  { key: "member", label: "会员", unit: "text", format: "text" },
  { key: "value", label: "数值(张)", unit: "count", format: "int" },
  { key: "change", label: "变动", unit: "count", format: "int" },
  { key: "net", label: "净值", unit: "count", format: "int" },
  { key: "ratio_pct", label: "占比", unit: "percent", format: "float2" },
];

const RELATED_TRADE_COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "related_party", label: "关联方", unit: "text", format: "text" },
  { key: "relation", label: "关联关系", unit: "text", format: "text" },
  { key: "is_controller", label: "是否控制方", unit: "text", format: "text" },
  { key: "trade_way", label: "交易方式", unit: "text", format: "text" },
  { key: "amount_wan", label: "交易金额(万)", unit: "万元", format: "float2" },
  { key: "currency", label: "币种", unit: "text", format: "text" },
  { key: "start_date", label: "起始日", unit: "date", format: "date" },
  { key: "end_date", label: "截止日", unit: "date", format: "date" },
  { key: "notice_date", label: "公告日期", unit: "date", format: "date" },
];

type SubTab = "billboard" | "related";

export default function OptionBillboardPanel({
  data,
  rawMd = "",
  relatedTradeData,
  relatedTradeRawMd = "",
  loading = false,
}: Props) {
  const [subTab, setSubTab] = useState<SubTab>("billboard");
  const items = (data?.items as unknown[] | undefined) ?? [];
  const relatedItems = (relatedTradeData?.items as unknown[] | undefined) ?? [];
  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-3 px-3 pt-2 flex-wrap">
        <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#FFB300]" />
          {subTab === "billboard" ? "期权龙虎榜（沪深300ETF嘉实 159919）" : "关联交易"}
          {subTab === "billboard" && items.length ? (
            <span className="text-[10px] text-text-muted font-normal">共 {items.length} 条</span>
          ) : null}
          {subTab === "related" && relatedItems.length ? (
            <span className="text-[10px] text-text-muted font-normal">共 {relatedItems.length} 条</span>
          ) : null}
        </div>
        <div className="flex gap-1">
          {(
            [
              ["billboard", "会员榜单"],
              ["related", "关联交易"],
            ] as [SubTab, string][]
          ).map(([key, label]) => (
            <button
              key={key}
              onClick={() => setSubTab(key)}
              className={`px-2 py-0.5 text-[11px] rounded transition-colors ${
                subTab === key
                  ? "bg-bg-hover text-text-primary"
                  : "text-text-secondary hover:text-text-primary"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      <div className="flex-1 min-h-0">
        {subTab === "billboard" ? (
          <FeatureDataTable
            columns={COLUMNS}
            data={data ?? undefined}
            kind={items.length ? "table" : "raw"}
            rawMd={rawMd}
            loading={loading}
            emptyText="暂无期权榜单数据"
          />
        ) : (
          <FeatureDataTable
            columns={RELATED_TRADE_COLUMNS}
            data={relatedTradeData ?? undefined}
            kind={relatedItems.length ? "table" : "raw"}
            rawMd={relatedTradeRawMd}
            loading={loading}
            emptyText="暂无关联交易数据"
          />
        )}
      </div>
    </div>
  );
}
