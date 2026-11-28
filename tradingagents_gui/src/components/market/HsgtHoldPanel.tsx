/**
 * HsgtHoldPanel — 沪深港通持股面板（Phase 17.13 / 17.14）。
 *
 * 数据来自东财数据中心 hsgtcg 域（四视图，受控选择）：
 *   - 北向持股板块排行 RPT_MUTUAL_BOARD_HOLDRANK_NEW（板块类型：行业/概念/地域）
 *   - 北向持股个股排行 RPT_MUTUAL_HOLDRANK_NEW（通道：沪股通/深股通，季频）— 17.14
 *   - 北向机构持股排行 RPT_NORTH_ORG_HOLDRANK_NEW（通道：北向合计/沪股通/深股通）— 17.14
 *   - 南向持股个股统计 RPT_MUTUAL_STOCK_HOLDRANKS（通道：港股通(沪)/港股通(深)）
 *
 * 后端已把持股数/市值归一为**亿股/亿元（南向为亿港元）**；
 * 占比/幅度**已是百分数**。经 `FeatureDataTable` 渲染（排序 / 分页 / raw 降级内置）。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

export type HsgtHoldView = "board" | "north" | "org" | "south";

export const HSGT_HOLD_VIEW_OPTIONS: { view: HsgtHoldView; name: string }[] = [
  { view: "board", name: "北向板块排行" },
  { view: "north", name: "北向个股排行" },
  { view: "org", name: "北向机构排行" },
  { view: "south", name: "南向个股统计" },
];

export const HSGT_HOLD_BOARD_TYPES: { type: string; name: string }[] = [
  { type: "industry", name: "行业" },
  { type: "concept", name: "概念" },
  { type: "region", name: "地域" },
];

export const HSGT_HOLD_NORTH_CHANNELS: { channel: string; name: string }[] = [
  { channel: "hgt", name: "沪股通" },
  { channel: "sgt", name: "深股通" },
];

export const HSGT_HOLD_ORG_CHANNELS: { channel: string; name: string }[] = [
  { channel: "north", name: "北向合计" },
  { channel: "hgt", name: "沪股通" },
  { channel: "sgt", name: "深股通" },
];

export const HSGT_HOLD_SOUTH_CHANNELS: { channel: string; name: string }[] = [
  { channel: "002", name: "港股通(沪)" },
  { channel: "004", name: "港股通(深)" },
];

interface Props {
  data?: Record<string, unknown> | null;
  rawMd?: string;
  view: HsgtHoldView;
  boardType: string;
  channel: string;
  onViewChange: (v: HsgtHoldView) => void;
  onBoardTypeChange: (t: string) => void;
  onChannelChange: (c: string) => void;
  loading?: boolean;
}

const BOARD_COLUMNS: FeatureColumn[] = [
  { key: "board", label: "板块", unit: "text", format: "text" },
  { key: "stock_count", label: "持股只数", unit: "count", format: "int" },
  { key: "shares", label: "持股数(亿股)", unit: "亿股", format: "float2" },
  { key: "hold_cap", label: "持股市值(亿元)", unit: "亿元", format: "float2" },
  { key: "add_cap", label: "增持市值(亿元)", unit: "亿元", format: "float2" },
  { key: "add_amp_pct", label: "增持幅度", unit: "percent", format: "float2" },
  { key: "shares_chg_pct", label: "持股数变动", unit: "percent", format: "float2" },
  { key: "board_ratio_pct", label: "占板块比", unit: "percent", format: "float2" },
  { key: "max_hold_stock", label: "重仓股", unit: "text", format: "text" },
  { key: "max_hold_cap", label: "重仓股市值(亿元)", unit: "亿元", format: "float2" },
  { key: "board_cap", label: "板块总市值(亿元)", unit: "亿元", format: "float2" },
];

const NORTH_COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "close", label: "收盘价(元)", unit: "元", format: "float2" },
  { key: "change_pct", label: "涨跌幅", unit: "percent", format: "float2" },
  { key: "shares", label: "持股数(亿股)", unit: "亿股", format: "float2" },
  { key: "org_count", label: "持股家数", unit: "count", format: "int" },
  { key: "hold_cap", label: "持股市值(亿元)", unit: "亿元", format: "float2" },
  { key: "free_ratio_pct", label: "占流通股比", unit: "percent", format: "float2" },
  { key: "total_ratio_pct", label: "占总股本比", unit: "percent", format: "float2" },
  { key: "board", label: "所属板块", unit: "text", format: "text" },
];

const ORG_COLUMNS: FeatureColumn[] = [
  { key: "org", label: "机构名称", unit: "text", format: "text" },
  { key: "stock_count", label: "持股只数", unit: "count", format: "int" },
  { key: "shares", label: "持股数(亿股)", unit: "亿股", format: "float2" },
  { key: "hold_cap", label: "持股市值(亿元)", unit: "亿元", format: "float2" },
  { key: "shares_chg_pct", label: "持股数变动", unit: "percent", format: "float2" },
  { key: "count_chg_pct", label: "持股只数变动", unit: "percent", format: "float2" },
  { key: "add_amp_pct", label: "增持幅度", unit: "percent", format: "float2" },
];

const SOUTH_COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "close", label: "收盘价(港元)", unit: "元", format: "float2" },
  { key: "change_pct", label: "涨跌幅", unit: "percent", format: "float2" },
  { key: "shares", label: "持股数(亿股)", unit: "亿股", format: "float2" },
  { key: "hold_cap", label: "持股市值(亿港元)", unit: "亿元", format: "float2" },
  { key: "total_ratio_pct", label: "占总股本比", unit: "percent", format: "float2" },
  { key: "shares_change", label: "持股数变动(万股)", unit: "万股", format: "float2" },
  { key: "add_cap", label: "增持市值(亿港元)", unit: "亿元", format: "float2" },
  { key: "add_amp_pct", label: "增持幅度", unit: "percent", format: "float2" },
  { key: "industry", label: "行业", unit: "text", format: "text" },
];

export default function HsgtHoldPanel({
  data,
  rawMd = "",
  view,
  boardType,
  channel,
  onViewChange,
  onBoardTypeChange,
  onChannelChange,
  loading = false,
}: Props) {
  const items = (data?.items as unknown[] | undefined) ?? [];
  const scope = (data?.scope as string | undefined) ?? "";
  const tradeDate = (data?.trade_date as string | undefined) ?? "";
  const total = (data?.total as number | undefined) ?? items.length;

  const columns =
    view === "south"
      ? SOUTH_COLUMNS
      : view === "north"
        ? NORTH_COLUMNS
        : view === "org"
          ? ORG_COLUMNS
          : BOARD_COLUMNS;
  const options: { value: string; name: string }[] =
    view === "south"
      ? HSGT_HOLD_SOUTH_CHANNELS.map((o) => ({ value: o.channel, name: o.name }))
      : view === "north"
        ? HSGT_HOLD_NORTH_CHANNELS.map((o) => ({ value: o.channel, name: o.name }))
        : view === "org"
          ? HSGT_HOLD_ORG_CHANNELS.map((o) => ({ value: o.channel, name: o.name }))
          : HSGT_HOLD_BOARD_TYPES.map((o) => ({ value: o.type, name: o.name }));
  const active = view === "board" ? boardType : channel;
  const onOptionChange = view === "board" ? onBoardTypeChange : onChannelChange;

  const metaBits = [scope, tradeDate].filter(Boolean);

  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-3 px-3 pt-2 flex-wrap">
        <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#FF6D00]" />
          沪深港通持股
          {metaBits.length ? (
            <span className="text-[10px] text-text-muted font-normal">
              {metaBits.join(" · ")}
              {total > 0 ? ` · 共 ${total} 条` : ""}
            </span>
          ) : null}
        </div>
        <div className="flex gap-1 flex-wrap">
          {HSGT_HOLD_VIEW_OPTIONS.map((opt) => (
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
          {options.map((opt) => (
            <button
              key={opt.value}
              onClick={() => onOptionChange(opt.value)}
              className={`px-2 py-0.5 text-[11px] rounded transition-colors ${
                active === opt.value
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
          emptyText="暂无沪深港通持股数据"
        />
      </div>
    </div>
  );
}
