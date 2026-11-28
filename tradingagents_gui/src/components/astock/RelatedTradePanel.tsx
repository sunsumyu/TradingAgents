/**
 * RelatedTradePanel — 关联交易面板（Phase 16.03）。
 *
 * 数据来自东财 RPT_RELATED_TRADE（个股关联交易公告，按公告日期降序，
 * 金额万元原值与公告互证）；经 `FeatureDataTable` 渲染（排序/分页/raw 降级内置）。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

interface Props {
  data?: Record<string, unknown> | null;
  rawMd?: string;
  loading?: boolean;
  ticker?: string;
}

const COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "related_party", label: "关联方", unit: "text", format: "text" },
  { key: "relation", label: "关联关系", unit: "text", format: "text" },
  { key: "is_controller", label: "是否控制方", unit: "text", format: "text" },
  { key: "trade_way", label: "交易方式", unit: "text", format: "text" },
  { key: "amount_wan", label: "交易金额(万元)", unit: "万元", format: "float2" },
  { key: "currency", label: "币种", unit: "text", format: "text" },
  { key: "start_date", label: "起始日", unit: "date", format: "date" },
  { key: "end_date", label: "截止日", unit: "date", format: "date" },
  { key: "notice_date", label: "公告日期", unit: "date", format: "date" },
];

export default function RelatedTradePanel({ data, rawMd = "", loading = false, ticker }: Props) {
  const items = (data?.items as unknown[] | undefined) ?? [];
  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="text-[12px] text-text-primary font-medium px-3 pt-3 flex items-center gap-2">
        <span className="w-1 h-3.5 rounded-full bg-[#9575CD]" />
        关联交易
        {items.length ? (
          <span className="text-[10px] text-text-muted font-normal">共 {items.length} 条</span>
        ) : null}
        {ticker ? <span className="text-[10px] text-text-muted font-normal">{ticker}</span> : null}
      </div>
      <FeatureDataTable
        columns={COLUMNS}
        data={data ?? undefined}
        kind={items.length ? "table" : "raw"}
        rawMd={rawMd}
        loading={loading}
        emptyText="暂无关联交易记录"
      />
    </div>
  );
}
