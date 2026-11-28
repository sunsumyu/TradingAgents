/**
 * LimitPoolPanel — 涨停板行情面板（Phase 17.06）。
 *
 * 数据来自东财 push2ex 涨停板行情（市场-日期型，五池）：
 *   - 涨停股池（zt_pool）：最新价/涨跌幅/成交额/市值/换手/封板资金/封板时间/炸板/连板/涨停统计
 *   - 跌停股池（dt_pool）：…/动态市盈率/封单资金/板上成交额/连续跌停/开板次数
 *   - 炸板股池（zb_pool）：…/涨停价/首次封板/炸板次数/振幅/涨速/涨停统计
 *   - 强势股池（qs_pool）：…/量比/涨速/是否新高/涨停统计
 *   - 次新股池（cx_pool）：…/开板几日/开板日期/上市日期/是否新高/涨停统计
 *
 * 后端已把价格换算为元、金额换算为亿元、封板时间格式化为 HH:MM:SS。
 * 经 `FeatureDataTable` 渲染（排序 / 分页 / raw 降级内置）。
 */

import { useState } from "react";
import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

interface Props {
  zt?: Record<string, unknown> | null;
  dt?: Record<string, unknown> | null;
  zb?: Record<string, unknown> | null;
  qs?: Record<string, unknown> | null;
  cx?: Record<string, unknown> | null;
  ztRawMd?: string;
  dtRawMd?: string;
  zbRawMd?: string;
  qsRawMd?: string;
  cxRawMd?: string;
  loading?: boolean;
}

const BASE_COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "名称", unit: "text", format: "text" },
  { key: "price", label: "最新价", unit: "元", format: "float2" },
  { key: "change_pct", label: "涨跌幅", unit: "percent", format: "float2" },
  { key: "amount_yi", label: "成交额(亿)", unit: "亿元", format: "float2" },
  { key: "float_mv_yi", label: "流通市值(亿)", unit: "亿元", format: "float2" },
  { key: "total_mv_yi", label: "总市值(亿)", unit: "亿元", format: "float2" },
  { key: "turnover_pct", label: "换手率", unit: "percent", format: "float2" },
];

const INDUSTRY_COL: FeatureColumn = { key: "industry", label: "所属行业", unit: "text", format: "text" };
const ZT_STAT_COL: FeatureColumn = { key: "zt_stat", label: "涨停统计", unit: "text", format: "text" };

const ZT_COLUMNS: FeatureColumn[] = [
  ...BASE_COLUMNS,
  { key: "seal_fund_yi", label: "封板资金(亿)", unit: "亿元", format: "float2" },
  { key: "first_seal_time", label: "首次封板", unit: "text", format: "text" },
  { key: "last_seal_time", label: "最后封板", unit: "text", format: "text" },
  { key: "break_count", label: "炸板次数", unit: "count", format: "int" },
  { key: "board_count", label: "连板数", unit: "count", format: "int" },
  ZT_STAT_COL,
  INDUSTRY_COL,
];

const DT_COLUMNS: FeatureColumn[] = [
  ...BASE_COLUMNS,
  { key: "pe", label: "动态市盈率", unit: "ratio", format: "float2" },
  { key: "seal_fund_yi", label: "封单资金(亿)", unit: "亿元", format: "float2" },
  { key: "last_seal_time", label: "最后封板", unit: "text", format: "text" },
  { key: "board_amount_yi", label: "板上成交额(亿)", unit: "亿元", format: "float2" },
  { key: "down_days", label: "连续跌停", unit: "count", format: "int" },
  { key: "open_count", label: "开板次数", unit: "count", format: "int" },
  INDUSTRY_COL,
];

const ZB_COLUMNS: FeatureColumn[] = [
  ...BASE_COLUMNS,
  { key: "limit_price", label: "涨停价", unit: "元", format: "float2" },
  { key: "first_seal_time", label: "首次封板", unit: "text", format: "text" },
  { key: "break_count", label: "炸板次数", unit: "count", format: "int" },
  { key: "amplitude_pct", label: "振幅", unit: "percent", format: "float2" },
  { key: "speed_pct", label: "涨速", unit: "percent", format: "float2" },
  ZT_STAT_COL,
  INDUSTRY_COL,
];

const QS_COLUMNS: FeatureColumn[] = [
  ...BASE_COLUMNS,
  { key: "limit_price", label: "涨停价", unit: "元", format: "float2" },
  { key: "volume_ratio", label: "量比", unit: "ratio", format: "float2" },
  { key: "speed_pct", label: "涨速", unit: "percent", format: "float2" },
  { key: "is_new_high", label: "是否新高", unit: "text", format: "text" },
  INDUSTRY_COL,
  ZT_STAT_COL,
];

const CX_COLUMNS: FeatureColumn[] = [
  ...BASE_COLUMNS,
  { key: "limit_price", label: "涨停价", unit: "元", format: "float2" },
  { key: "open_days", label: "开板几日", unit: "count", format: "int" },
  { key: "open_date", label: "开板日期", unit: "date", format: "date" },
  { key: "ipo_date", label: "上市日期", unit: "date", format: "date" },
  { key: "is_new_high", label: "是否新高", unit: "text", format: "text" },
  ZT_STAT_COL,
  INDUSTRY_COL,
];

type SubTab = "zt" | "dt" | "zb" | "qs" | "cx";

const SUB_TABS: [SubTab, string, string][] = [
  ["zt", "涨停", "涨停股池"],
  ["dt", "跌停", "跌停股池"],
  ["zb", "炸板", "炸板股池"],
  ["qs", "强势", "强势股池"],
  ["cx", "次新", "次新股池"],
];

export default function LimitPoolPanel({
  zt,
  dt,
  zb,
  qs,
  cx,
  ztRawMd = "",
  dtRawMd = "",
  zbRawMd = "",
  qsRawMd = "",
  cxRawMd = "",
  loading = false,
}: Props) {
  const [subTab, setSubTab] = useState<SubTab>("zt");

  const conf: Record<
    SubTab,
    { data?: Record<string, unknown> | null; rawMd: string; cols: FeatureColumn[]; empty: string }
  > = {
    zt: { data: zt, rawMd: ztRawMd, cols: ZT_COLUMNS, empty: "暂无涨停股" },
    dt: { data: dt, rawMd: dtRawMd, cols: DT_COLUMNS, empty: "暂无跌停股" },
    zb: { data: zb, rawMd: zbRawMd, cols: ZB_COLUMNS, empty: "暂无炸板股" },
    qs: { data: qs, rawMd: qsRawMd, cols: QS_COLUMNS, empty: "暂无强势股" },
    cx: { data: cx, rawMd: cxRawMd, cols: CX_COLUMNS, empty: "暂无次新股" },
  };
  const c = conf[subTab];
  const items = (c.data?.items as unknown[] | undefined) ?? [];
  const tradeDate = (c.data?.trade_date as string | undefined) ?? "";

  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-3 px-3 pt-2">
        <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#FF6D00]" />
          涨停板行情
          {tradeDate ? (
            <span className="text-[10px] text-text-muted font-normal">{tradeDate}</span>
          ) : null}
        </div>
        <div className="flex gap-1">
          {SUB_TABS.map(([key, label]) => (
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
        <FeatureDataTable
          columns={c.cols}
          data={c.data ?? undefined}
          kind={items.length ? "table" : "raw"}
          rawMd={c.rawMd}
          loading={loading}
          emptyText={c.empty}
        />
      </div>
    </div>
  );
}
