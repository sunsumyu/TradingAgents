/**
 * IpoYieldPanel — 打新收益率面板（Phase 17.18）。
 *
 * 数据来自东财数据中心 RPTA_APP_IPOAPPLY（已上市新股打新收益率排行）：
 *   发行价 / 最新价(元)、网上/网下中签率(%)、总发行数量(万股)、
 *   开盘溢价 / 首日涨幅 / 打新收益率(%)——三个收益率均为「价格 ÷ 发行价 − 1」
 *   且后端已数值互证；排序口径：按上市日 / 收益率排行。
 *
 * 经 `FeatureDataTable` 渲染（排序 / 分页 / raw 降级内置）。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

export type IpoYieldOrder = "date" | "yield";

export const IPO_YIELD_ORDERS: { order: IpoYieldOrder; name: string }[] = [
  { order: "date", name: "按上市日" },
  { order: "yield", name: "收益率排行" },
];

interface Props {
  data?: Record<string, unknown> | null;
  rawMd?: string;
  order: IpoYieldOrder;
  onOrderChange: (o: IpoYieldOrder) => void;
  loading?: boolean;
}

const COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "issue_price", label: "发行价(元)", unit: "元", format: "float2" },
  { key: "latest_price", label: "最新价(元)", unit: "元", format: "float2" },
  { key: "online_lwr_pct", label: "网上中签率", unit: "percent", format: "float4" },
  { key: "offline_ratio_pct", label: "网下中签率", unit: "percent", format: "float4" },
  { key: "issue_shares", label: "总发行数量(万股)", unit: "万股", format: "float2" },
  { key: "open_premium_pct", label: "开盘溢价", unit: "percent", format: "float2" },
  { key: "first_day_pct", label: "首日涨幅", unit: "percent", format: "float2" },
  { key: "ipo_yield_pct", label: "打新收益率", unit: "percent", format: "float2" },
  { key: "listing_date", label: "上市日期", unit: "date", format: "date" },
];

export default function IpoYieldPanel({
  data,
  rawMd = "",
  order,
  onOrderChange,
  loading = false,
}: Props) {
  const items = (data?.items as unknown[] | undefined) ?? [];
  const scope = (data?.scope as string | undefined) ?? "";
  const tradeDate = (data?.trade_date as string | undefined) ?? "";
  const total = (data?.total as number | undefined) ?? items.length;

  const metaBits = [scope, tradeDate].filter(Boolean);

  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-3 px-3 pt-2 flex-wrap">
        <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#3949AB]" />
          打新收益率
          {metaBits.length ? (
            <span className="text-[10px] text-text-muted font-normal">
              {metaBits.join(" · ")}
              {total > 0 ? ` · 共 ${total} 条` : ""}
            </span>
          ) : null}
        </div>
        <div className="flex gap-1 flex-wrap">
          {IPO_YIELD_ORDERS.map((opt) => (
            <button
              key={opt.order}
              onClick={() => onOrderChange(opt.order)}
              className={`px-2 py-0.5 text-[11px] rounded transition-colors ${
                order === opt.order
                  ? "bg-bg-hover text-text-primary"
                  : "text-text-secondary hover:text-text-primary"
              }`}
            >
              {opt.name}
            </button>
          ))}
        </div>
      </div>
      <div className="flex-1 min-h-0">
        <FeatureDataTable
          columns={COLUMNS}
          data={data ?? undefined}
          kind={items.length ? "table" : "raw"}
          rawMd={rawMd}
          loading={loading}
          emptyText="暂无打新收益率数据"
        />
      </div>
    </div>
  );
}
