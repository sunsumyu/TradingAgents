/**
 * HolderNumRankPanel — 股东户数排行 / 筹码集中度面板（Phase 17.17）。
 *
 * 数据来自东财数据中心 gdhs 域（市场级最新快照）：
 *   RPT_HOLDERNUMLATEST — 每股仅含最新披露期一行，排序口径：筹码集中 / 筹码分散 / 户数最多。
 *
 * 后端已把户均持股市值归一为**万元**、户均持股数量归一为**万股**、
 * 总市值归一为**亿元**、总股本归一为**亿股**；增减比例 / 区间涨跌幅**已是百分数**。
 * 经 `FeatureDataTable` 渲染（排序 / 分页 / raw 降级内置）。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

export type HolderNumOrder = "concentrate" | "disperse" | "most";

export const HOLDER_NUM_ORDERS: { order: HolderNumOrder; name: string }[] = [
  { order: "concentrate", name: "筹码集中" },
  { order: "disperse", name: "筹码分散" },
  { order: "most", name: "户数最多" },
];

interface Props {
  data?: Record<string, unknown> | null;
  rawMd?: string;
  order: HolderNumOrder;
  onOrderChange: (o: HolderNumOrder) => void;
  loading?: boolean;
}

const COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "holder_num", label: "股东户数(户)", unit: "count", format: "int" },
  { key: "pre_holder_num", label: "上期户数(户)", unit: "count", format: "int" },
  { key: "holder_change", label: "户数增减(户)", unit: "count", format: "int" },
  { key: "chg_ratio_pct", label: "增减比例", unit: "percent", format: "signed" },
  { key: "interval_pct", label: "区间涨跌幅", unit: "percent", format: "signed" },
  { key: "avg_market_cap", label: "户均持股市值(万元)", unit: "万元", format: "float2" },
  { key: "avg_hold_num", label: "户均持股数量(万股)", unit: "万股", format: "float2" },
  { key: "total_market_cap", label: "总市值(亿元)", unit: "亿元", format: "float2" },
  { key: "total_shares", label: "总股本(亿股)", unit: "亿股", format: "float2" },
  { key: "end_date", label: "统计截止日", unit: "date", format: "date" },
  { key: "notice_date", label: "公告日期", unit: "date", format: "date" },
];

export default function HolderNumRankPanel({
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
          <span className="w-1 h-3.5 rounded-full bg-[#00897B]" />
          股东户数排行
          {metaBits.length ? (
            <span className="text-[10px] text-text-muted font-normal">
              {metaBits.join(" · ")}
              {total > 0 ? ` · 共 ${total} 条` : ""}
            </span>
          ) : null}
        </div>
        <div className="flex gap-1 flex-wrap">
          {HOLDER_NUM_ORDERS.map((opt) => (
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
          emptyText="暂无股东户数排行数据"
        />
      </div>
    </div>
  );
}
