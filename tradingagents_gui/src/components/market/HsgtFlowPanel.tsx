/**
 * HsgtFlowPanel — 沪深港通面板（Phase 17.11）。
 *
 * 数据来自东财数据中心 hsgt 域（三视图，受控选择）：
 *   - 成交历史 RPT_MUTUAL_DEAL_HISTORY（通道：北向/沪股通/深股通/南向/港股通沪/港股通深）
 *   - 十大成交股 RPT_MUTUAL_TOP10DEAL（通道：沪股通/深股通/港股通沪/港股通深）
 *   - 北向资金净买额 RPT_NORTH_NETBUY（周期：日/周/月/季/年）
 *
 * 后端已把成交历史金额百万元→亿元、持股市值元→亿元、十大成交金额元→亿元；
 * 涨跌幅/占比**已是百分数**。
 * 经 `FeatureDataTable` 渲染（排序 / 分页 / raw 降级内置）。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

export type HsgtView = "history" | "top10" | "netbuy";

export const HSGT_VIEW_OPTIONS: { view: HsgtView; name: string }[] = [
  { view: "history", name: "成交历史" },
  { view: "top10", name: "十大成交" },
  { view: "netbuy", name: "北向净买额" },
];

export const HSGT_HISTORY_CHANNELS: { channel: string; name: string }[] = [
  { channel: "north", name: "北向资金" },
  { channel: "hgt", name: "沪股通" },
  { channel: "sgt", name: "深股通" },
  { channel: "south", name: "南向资金" },
  { channel: "ggth", name: "港股通(沪)" },
  { channel: "ggts", name: "港股通(深)" },
];

export const HSGT_TOP10_CHANNELS: { channel: string; name: string }[] = [
  { channel: "hgt", name: "沪股通" },
  { channel: "sgt", name: "深股通" },
  { channel: "ggth", name: "港股通(沪)" },
  { channel: "ggts", name: "港股通(深)" },
];

export const HSGT_NETBUY_PERIODS: { period: string; name: string }[] = [
  { period: "d", name: "日" },
  { period: "w", name: "周" },
  { period: "m", name: "月" },
  { period: "q", name: "季" },
  { period: "y", name: "年" },
];

interface Props {
  data?: Record<string, unknown> | null;
  rawMd?: string;
  view: HsgtView;
  channel: string;
  period: string;
  onViewChange: (v: HsgtView) => void;
  onChannelChange: (c: string) => void;
  onPeriodChange: (p: string) => void;
  loading?: boolean;
}

const HISTORY_COLUMNS: FeatureColumn[] = [
  { key: "trade_date", label: "日期", unit: "date", format: "date" },
  { key: "net_buy", label: "当日成交净买额(亿元)", unit: "亿元", format: "float2" },
  { key: "buy_amt", label: "买入成交额(亿元)", unit: "亿元", format: "float2" },
  { key: "sell_amt", label: "卖出成交额(亿元)", unit: "亿元", format: "float2" },
  { key: "accum_net_buy", label: "历史累计净买额(亿元)", unit: "亿元", format: "float2" },
  { key: "deal_amt", label: "成交金额(亿元)", unit: "亿元", format: "float2" },
  { key: "lead_stock", label: "领涨股", unit: "text", format: "text" },
  { key: "lead_change_pct", label: "领涨股涨跌幅", unit: "percent", format: "float2" },
  { key: "index_close", label: "指数收盘", unit: "元", format: "float2" },
  { key: "index_change_pct", label: "指数涨跌幅", unit: "percent", format: "float2" },
  { key: "hold_cap", label: "持股市值(亿元)", unit: "亿元", format: "float2" },
];

const TOP10_COLUMNS: FeatureColumn[] = [
  { key: "rank", label: "排名", unit: "count", format: "int" },
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "close", label: "收盘价", unit: "元", format: "float2" },
  { key: "change_pct", label: "涨跌幅", unit: "percent", format: "float2" },
  { key: "net_buy", label: "净买额(亿元)", unit: "亿元", format: "float2" },
  { key: "buy_amt", label: "买入金额(亿元)", unit: "亿元", format: "float2" },
  { key: "sell_amt", label: "卖出金额(亿元)", unit: "亿元", format: "float2" },
  { key: "deal_amt", label: "成交金额(亿元)", unit: "亿元", format: "float2" },
  { key: "mutual_ratio", label: "占成交比", unit: "percent", format: "float2" },
  { key: "turnover", label: "换手率", unit: "percent", format: "float2" },
];

const NETBUY_COLUMNS: FeatureColumn[] = [
  { key: "trade_date", label: "日期", unit: "date", format: "date" },
  { key: "net_buy", label: "净买额(亿元)", unit: "亿元", format: "float2" },
  { key: "hgt_net_buy", label: "沪股通净买额(亿元)", unit: "亿元", format: "float2" },
  { key: "sgt_net_buy", label: "深股通净买额(亿元)", unit: "亿元", format: "float2" },
  { key: "index_price", label: "沪深300", unit: "元", format: "float2" },
];

export default function HsgtFlowPanel({
  data,
  rawMd = "",
  view,
  channel,
  period,
  onViewChange,
  onChannelChange,
  onPeriodChange,
  loading = false,
}: Props) {
  const items = (data?.items as unknown[] | undefined) ?? [];
  const scope = (data?.scope as string | undefined) ?? "";
  const tradeDate = (data?.trade_date as string | undefined) ?? "";
  const total = (data?.total as number | undefined) ?? items.length;

  const channels = view === "top10" ? HSGT_TOP10_CHANNELS : HSGT_HISTORY_CHANNELS;
  const columns =
    view === "top10" ? TOP10_COLUMNS : view === "netbuy" ? NETBUY_COLUMNS : HISTORY_COLUMNS;

  const metaBits = [scope, tradeDate].filter(Boolean);

  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-3 px-3 pt-2 flex-wrap">
        <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#FF6D00]" />
          沪深港通
          {metaBits.length ? (
            <span className="text-[10px] text-text-muted font-normal">
              {metaBits.join(" · ")}
              {total > 0 ? ` · 共 ${total} 条` : ""}
            </span>
          ) : null}
        </div>
        <div className="flex gap-1 flex-wrap">
          {HSGT_VIEW_OPTIONS.map((opt) => (
            <button
              key={opt.view}
              onClick={() => onViewChange(opt.view)}
              className={`px-2 py-0.5 text-[11px] rounded transition-colors ${
                view === opt.view
                  ? "bg-bg-hover text-text-primary"
                  : "text-text-secondary hover:text-text-primary"
              }`}
            >
              {opt.name}
            </button>
          ))}
          <span className="w-px self-stretch bg-[#2A2E39] mx-1" />
          {view === "netbuy"
            ? HSGT_NETBUY_PERIODS.map((opt) => (
                <button
                  key={opt.period}
                  onClick={() => onPeriodChange(opt.period)}
                  className={`px-2 py-0.5 text-[11px] rounded transition-colors ${
                    period === opt.period
                      ? "bg-bg-hover text-text-primary"
                      : "text-text-secondary hover:text-text-primary"
                  }`}
                >
                  {opt.name}
                </button>
              ))
            : channels.map((opt) => (
                <button
                  key={opt.channel}
                  onClick={() => onChannelChange(opt.channel)}
                  className={`px-2 py-0.5 text-[11px] rounded transition-colors ${
                    channel === opt.channel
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
          columns={columns}
          data={data ?? undefined}
          kind={items.length ? "table" : "raw"}
          rawMd={rawMd}
          loading={loading}
          emptyText="暂无沪深港通数据"
        />
      </div>
    </div>
  );
}
