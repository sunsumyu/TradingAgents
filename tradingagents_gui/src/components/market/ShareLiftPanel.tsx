/**
 * ShareLiftPanel — 限售解禁面板（Phase 17.16）。
 *
 * 数据来自东财数据中心 xsjj 域（限售解禁 / 解禁日历，三视图）：
 *   RPT_LIFT_STAGE              — 个股解禁明细（每批次一行）
 *   RPT_LIFTDAY_STA / _WEEK / _MONTH — 解禁日历（按日/周/月 × 指数）
 *   RPT_LIFT_STA                — 本周期解禁汇总（月/季/年）
 *
 * 后端已把解禁数量归一为**万股**、解禁市值归一为**万元**；
 * 占比（占解禁前流通市值 / 占总股本）与涨跌幅**已是百分数**。
 * 经 `FeatureDataTable` 渲染（排序 / 分页 / raw 降级内置）。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

export type ShareLiftView = "detail" | "calendar" | "summary";

export const SHARE_LIFT_VIEW_OPTIONS: { view: ShareLiftView; name: string }[] = [
  { view: "detail", name: "解禁明细" },
  { view: "calendar", name: "解禁日历" },
  { view: "summary", name: "解禁统计" },
];

export type ShareLiftPeriod = "day" | "week" | "month";
export const SHARE_LIFT_PERIODS: { period: ShareLiftPeriod; name: string }[] = [
  { period: "day", name: "日" },
  { period: "week", name: "周" },
  { period: "month", name: "月" },
];

export type ShareLiftMarket = "all" | "sha" | "sza" | "kcb" | "cyb" | "bja";
export const SHARE_LIFT_MARKETS: { market: ShareLiftMarket; name: string }[] = [
  { market: "all", name: "全部" },
  { market: "sha", name: "沪A" },
  { market: "sza", name: "深A" },
  { market: "kcb", name: "科创板" },
  { market: "cyb", name: "创业板" },
  { market: "bja", name: "北交所" },
];

export type ShareLiftCycle = "month" | "quarter" | "year";
export const SHARE_LIFT_CYCLES: { cycle: ShareLiftCycle; name: string }[] = [
  { cycle: "month", name: "月" },
  { cycle: "quarter", name: "季" },
  { cycle: "year", name: "年" },
];

interface Props {
  data?: Record<string, unknown> | null;
  rawMd?: string;
  view: ShareLiftView;
  onViewChange: (v: ShareLiftView) => void;
  period: ShareLiftPeriod;
  onPeriodChange: (p: ShareLiftPeriod) => void;
  market: ShareLiftMarket;
  onMarketChange: (m: ShareLiftMarket) => void;
  cycle: ShareLiftCycle;
  onCycleChange: (c: ShareLiftCycle) => void;
  loading?: boolean;
}

const DETAIL_COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "free_date", label: "解禁时间", unit: "date", format: "date" },
  { key: "shares_type", label: "限售股类型", unit: "text", format: "text" },
  { key: "current_shares", label: "解禁数量(万股)", unit: "万股", format: "float2" },
  { key: "able_shares", label: "实际解禁数量(万股)", unit: "万股", format: "float2" },
  { key: "lift_cap", label: "实际解禁市值(万元)", unit: "万元", format: "float2" },
  { key: "free_ratio_pct", label: "占解禁前流通市值比例", unit: "percent", format: "float2" },
  { key: "close", label: "最新收盘价(元)", unit: "元", format: "float2" },
  { key: "b20_pct", label: "解禁前20日涨跌幅", unit: "percent", format: "float2" },
  { key: "a20_pct", label: "解禁后20日涨跌幅", unit: "percent", format: "float2" },
  { key: "total_ratio_pct", label: "占总股本比", unit: "percent", format: "float2" },
  { key: "holder_num", label: "批次股东数(家)", unit: "count", format: "int" },
];

const CALENDAR_COLUMNS: FeatureColumn[] = [
  { key: "when", label: "时间", unit: "date", format: "date" },
  { key: "org_count", label: "解禁股票家数(家)", unit: "count", format: "int" },
  { key: "lift_shares", label: "解禁数量(万股)", unit: "万股", format: "float2" },
  { key: "lift_cap", label: "实际解禁市值(万元)", unit: "万元", format: "float2" },
  { key: "index_price", label: "对照指数", unit: "ratio", format: "float2" },
  { key: "index_chg_pct", label: "指数涨跌幅", unit: "percent", format: "float2" },
];

const SUMMARY_COLUMNS: FeatureColumn[] = [
  { key: "cycle", label: "周期", unit: "text", format: "text" },
  { key: "org_count", label: "解禁股票家数(家)", unit: "count", format: "int" },
  { key: "lift_shares", label: "解禁数量(万股)", unit: "万股", format: "float2" },
  { key: "lift_cap", label: "解禁市值(万元)", unit: "万元", format: "float2" },
];

function Selector<T extends string>({
  options,
  value,
  onChange,
  labelOf,
}: {
  options: T[];
  value: T;
  onChange: (v: T) => void;
  labelOf: (v: T) => string;
}) {
  return (
    <div className="flex gap-1 flex-wrap">
      {options.map((opt) => (
        <button
          key={opt}
          onClick={() => onChange(opt)}
          className={`px-2 py-0.5 text-[11px] rounded transition-colors ${
            value === opt
              ? "bg-bg-hover text-text-primary"
              : "text-text-secondary hover:text-text-primary"
          }`}
        >
          {labelOf(opt)}
        </button>
      ))}
    </div>
  );
}

export default function ShareLiftPanel({
  data,
  rawMd = "",
  view,
  onViewChange,
  period,
  onPeriodChange,
  market,
  onMarketChange,
  cycle,
  onCycleChange,
  loading = false,
}: Props) {
  const items = (data?.items as unknown[] | undefined) ?? [];
  const scope = (data?.scope as string | undefined) ?? "";
  const total = (data?.total as number | undefined) ?? items.length;

  const columns =
    view === "detail"
      ? DETAIL_COLUMNS
      : view === "calendar"
        ? CALENDAR_COLUMNS
        : SUMMARY_COLUMNS;

  const metaBits = [scope].filter(Boolean);

  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-3 px-3 pt-2 flex-wrap">
        <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#8E24AA]" />
          限售解禁
          {metaBits.length ? (
            <span className="text-[10px] text-text-muted font-normal">
              {metaBits.join(" · ")}
              {total > 0 ? ` · 共 ${total} 条` : ""}
            </span>
          ) : null}
        </div>
        <Selector
          options={SHARE_LIFT_VIEW_OPTIONS.map((o) => o.view)}
          value={view}
          onChange={onViewChange}
          labelOf={(v) => SHARE_LIFT_VIEW_OPTIONS.find((o) => o.view === v)?.name ?? v}
        />
        {view === "calendar" ? (
          <>
            <Selector
              options={SHARE_LIFT_PERIODS.map((o) => o.period)}
              value={period}
              onChange={onPeriodChange}
              labelOf={(v) => SHARE_LIFT_PERIODS.find((o) => o.period === v)?.name ?? v}
            />
            <Selector
              options={SHARE_LIFT_MARKETS.map((o) => o.market)}
              value={market}
              onChange={onMarketChange}
              labelOf={(v) => SHARE_LIFT_MARKETS.find((o) => o.market === v)?.name ?? v}
            />
          </>
        ) : null}
        {view === "summary" ? (
          <Selector
            options={SHARE_LIFT_CYCLES.map((o) => o.cycle)}
            value={cycle}
            onChange={onCycleChange}
            labelOf={(v) => SHARE_LIFT_CYCLES.find((o) => o.cycle === v)?.name ?? v}
          />
        ) : null}
      </div>
      <div className="flex-1 min-h-0">
        <FeatureDataTable
          columns={columns}
          data={data ?? undefined}
          kind={items.length ? "table" : "raw"}
          rawMd={rawMd}
          loading={loading}
          emptyText="暂无限售解禁数据"
        />
      </div>
    </div>
  );
}
