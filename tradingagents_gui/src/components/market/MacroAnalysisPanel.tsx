/**
 * MacroAnalysisPanel — 宏观分析（对标通达信「宏观分析」）。
 *
 * Layout:
 * - Left: category list (GDP/就业保障/居民生活/…)
 * - Right: GDP trend chart placeholder + quarterly data tables
 */

import { useState } from "react";
import type { FeatureColumn, MacroAnalysisData } from "../../lib/types";
import GenericDataTable from "../shared/GenericDataTable";
import MarkdownRenderer from "../shared/Markdown";

interface Props {
  data?: MacroAnalysisData;
  rawMd: string;
  /** Phase 13 批次：macro_cpi 结构化数据 {items:[{date,value,prev}]} */
  cpiData?: Record<string, unknown>;
  /** Phase 13 批次：macro_pmi 结构化数据 {items:[{quarter,index,yoy,mom}]} */
  pmiData?: Record<string, unknown>;
  /** Phase 17.19 批次：macro_rrr 结构化数据（存款准备金率历次调整） */
  rrrData?: Record<string, unknown>;
  /** Phase 17.19 批次：macro_credit 结构化数据（新增人民币贷款月度） */
  creditData?: Record<string, unknown>;
  /** Phase 17.21 批次：macro_supply 结构化数据（货币供应量 M2/M1/M0 月度） */
  supplyData?: Record<string, unknown>;
  /** Phase 17.22 批次：macro_retail 结构化数据（社会消费品零售总额月度） */
  retailData?: Record<string, unknown>;
  /** Phase 17.22 批次：macro_industrial 结构化数据（工业增加值增长月度） */
  industrialData?: Record<string, unknown>;
  /** Phase 17.22 批次：macro_investment 结构化数据（城镇固定资产投资月度） */
  investmentData?: Record<string, unknown>;
  /** Phase 17.23 批次：macro_customs 结构化数据（海关进出口月度，亿美元） */
  customsData?: Record<string, unknown>;
  /** Phase 17.23 批次：macro_reserves 结构化数据（外汇和黄金储备月度，亿美元） */
  reservesData?: Record<string, unknown>;
  /** Phase 17.24 批次：macro_fiscal_income 结构化数据（财政收入月度，亿元） */
  fiscalIncomeData?: Record<string, unknown>;
  /** Phase 17.24 批次：macro_tax 结构化数据（全国税收收入季度，亿元） */
  taxData?: Record<string, unknown>;
  /** Phase 17.25 批次：macro_boom_index 结构化数据（企业景气指数季度） */
  boomIndexData?: Record<string, unknown>;
  /** Phase 17.25 批次：macro_consumer_confidence 结构化数据（消费者信心指数月度） */
  confidenceData?: Record<string, unknown>;
  /** Phase 17.25 批次：macro_goods_index 结构化数据（企业商品价格指数月度） */
  goodsIndexData?: Record<string, unknown>;
  /** Phase 17.26 批次：macro_forex_deposit 结构化数据（本外币存款月度，亿元） */
  forexDepositData?: Record<string, unknown>;
  /** Phase 17.26 批次：macro_forex_loan 结构化数据（外汇贷款月度，亿美元） */
  forexLoanData?: Record<string, unknown>;
  /** Phase 17.26 批次：macro_fdi 结构化数据（外商直接投资年度，亿美元） */
  fdiData?: Record<string, unknown>;
  /** Phase 17.27 批次：macro_house_price 结构化数据（70城住宅销售价格指数，指数口径） */
  housePriceData?: Record<string, unknown>;
  /** Phase 17.28 批次：macro_lpr 结构化数据（LPR 报价与贷款基准利率） */
  lprData?: Record<string, unknown>;
  /** Phase 17.28 批次：macro_treasury_yield 结构化数据（中美国债收益率日度） */
  treasuryYieldData?: Record<string, unknown>;
  /** Phase 17.30 批次：macro_oil_price 结构化数据（全国各省成品油零售价，元/升） */
  oilPriceData?: Record<string, unknown>;
  /** Phase 17.30 批次：macro_oil_adjust 结构化数据（成品油调价历史，元/吨） */
  oilAdjustData?: Record<string, unknown>;
  /** Phase 17.34 批次：macro_ppi 结构化数据（工业生产者出厂价格指数月度） */
  ppiData?: Record<string, unknown>;
}

const CPI_COLUMNS: FeatureColumn[] = [
  { key: "date", label: "月份", unit: "date", format: "date" },
  { key: "value", label: "CPI 同比", unit: "percent", format: "float2" },
  { key: "prev", label: "前值", unit: "percent", format: "float2" },
];

const PMI_COLUMNS: FeatureColumn[] = [
  { key: "quarter", label: "季度", unit: "text", format: "text" },
  { key: "index", label: "景气指数", unit: "count", format: "float2" },
  { key: "yoy", label: "同比", unit: "percent", format: "float2" },
  { key: "mom", label: "环比", unit: "percent", format: "float2" },
];

const RRR_COLUMNS: FeatureColumn[] = [
  { key: "publish_date", label: "公布日期", unit: "date", format: "date" },
  { key: "effective_date", label: "生效日期", unit: "date", format: "date" },
  { key: "large_before", label: "大型-调整前", unit: "percent", format: "float2" },
  { key: "large_after", label: "大型-调整后", unit: "percent", format: "float2" },
  { key: "large_change", label: "大型-调整幅度", unit: "percent", format: "signed" },
  { key: "small_before", label: "中小-调整前", unit: "percent", format: "float2" },
  { key: "small_after", label: "中小-调整后", unit: "percent", format: "float2" },
  { key: "small_change", label: "中小-调整幅度", unit: "percent", format: "signed" },
];

const CREDIT_COLUMNS: FeatureColumn[] = [
  { key: "month", label: "月份", unit: "text", format: "text" },
  { key: "loan", label: "新增人民币贷款(亿元)", unit: "亿元", format: "signed" },
  { key: "yoy_pct", label: "同比", unit: "percent", format: "signed" },
  { key: "mom_pct", label: "环比", unit: "percent", format: "signed" },
  { key: "accumulate", label: "累计(亿元)", unit: "亿元", format: "float2" },
  { key: "accumulate_yoy_pct", label: "累计同比", unit: "percent", format: "signed" },
];

const SUPPLY_COLUMNS: FeatureColumn[] = [
  { key: "month", label: "月份", unit: "text", format: "text" },
  { key: "m2", label: "M2(亿元)", unit: "亿元", format: "float2" },
  { key: "m2_yoy_pct", label: "M2同比", unit: "percent", format: "float2" },
  { key: "m2_mom_pct", label: "M2环比", unit: "percent", format: "float2" },
  { key: "m1", label: "M1(亿元)", unit: "亿元", format: "float2" },
  { key: "m1_yoy_pct", label: "M1同比", unit: "percent", format: "float2" },
  { key: "m1_mom_pct", label: "M1环比", unit: "percent", format: "float2" },
  { key: "m0", label: "M0(亿元)", unit: "亿元", format: "float2" },
  { key: "m0_yoy_pct", label: "M0同比", unit: "percent", format: "float2" },
  { key: "m0_mom_pct", label: "M0环比", unit: "percent", format: "float2" },
];

const RETAIL_COLUMNS: FeatureColumn[] = [
  { key: "month", label: "月份", unit: "text", format: "text" },
  { key: "retail", label: "当月(亿元)", unit: "亿元", format: "float2" },
  { key: "retail_yoy_pct", label: "同比", unit: "percent", format: "float2" },
  { key: "retail_mom_pct", label: "环比", unit: "percent", format: "float2" },
  { key: "retail_accumulate", label: "累计(亿元)", unit: "亿元", format: "float2" },
  { key: "retail_accumulate_yoy_pct", label: "累计同比", unit: "percent", format: "float2" },
];

const INDUSTRIAL_COLUMNS: FeatureColumn[] = [
  { key: "month", label: "月份", unit: "text", format: "text" },
  { key: "yoy_pct", label: "同比增长", unit: "percent", format: "float2" },
  { key: "accumulate_pct", label: "累计增长", unit: "percent", format: "float2" },
];

const INVESTMENT_COLUMNS: FeatureColumn[] = [
  { key: "month", label: "月份", unit: "text", format: "text" },
  { key: "invest", label: "当月(亿元)", unit: "亿元", format: "float2" },
  { key: "invest_yoy_pct", label: "同比", unit: "percent", format: "float2" },
  { key: "invest_mom_pct", label: "环比", unit: "percent", format: "float2" },
  { key: "invest_accumulate", label: "自年初累计(亿元)", unit: "亿元", format: "float2" },
];

const CUSTOMS_COLUMNS: FeatureColumn[] = [
  { key: "month", label: "月份", unit: "text", format: "text" },
  { key: "export", label: "出口当月(亿美元)", unit: "亿元", format: "float2" },
  { key: "export_yoy_pct", label: "出口同比", unit: "percent", format: "float2" },
  { key: "export_mom_pct", label: "出口环比", unit: "percent", format: "float2" },
  { key: "import", label: "进口当月(亿美元)", unit: "亿元", format: "float2" },
  { key: "import_yoy_pct", label: "进口同比", unit: "percent", format: "float2" },
  { key: "import_mom_pct", label: "进口环比", unit: "percent", format: "float2" },
  { key: "export_accumulate", label: "出口累计(亿美元)", unit: "亿元", format: "float2" },
  { key: "export_accumulate_yoy_pct", label: "出口累计同比", unit: "percent", format: "float2" },
  { key: "import_accumulate", label: "进口累计(亿美元)", unit: "亿元", format: "float2" },
  { key: "import_accumulate_yoy_pct", label: "进口累计同比", unit: "percent", format: "float2" },
];

const RESERVES_COLUMNS: FeatureColumn[] = [
  { key: "month", label: "月份", unit: "text", format: "text" },
  { key: "forex", label: "外汇储备(亿美元)", unit: "亿元", format: "float2" },
  { key: "forex_yoy_pct", label: "外汇储备同比", unit: "percent", format: "float2" },
  { key: "forex_mom_pct", label: "外汇储备环比", unit: "percent", format: "float2" },
  { key: "gold", label: "黄金储备(亿美元)", unit: "亿元", format: "float2" },
  { key: "gold_yoy_pct", label: "黄金储备同比", unit: "percent", format: "float2" },
  { key: "gold_mom_pct", label: "黄金储备环比", unit: "percent", format: "float2" },
];

const FISCAL_INCOME_COLUMNS: FeatureColumn[] = [
  { key: "month", label: "月份", unit: "text", format: "text" },
  { key: "income", label: "当月(亿元)", unit: "亿元", format: "float2" },
  { key: "income_yoy_pct", label: "同比", unit: "percent", format: "float2" },
  { key: "income_mom_pct", label: "环比", unit: "percent", format: "float2" },
  { key: "income_accumulate", label: "累计(亿元)", unit: "亿元", format: "float2" },
  { key: "income_accumulate_yoy_pct", label: "累计同比", unit: "percent", format: "float2" },
];

const TAX_COLUMNS: FeatureColumn[] = [
  { key: "quarter", label: "季度", unit: "text", format: "text" },
  { key: "tax_income", label: "税收收入合计(亿元)", unit: "亿元", format: "float2" },
  { key: "tax_income_yoy_pct", label: "较上年同期", unit: "percent", format: "float2" },
  { key: "tax_income_mom_pct", label: "季度环比", unit: "percent", format: "float2" },
];

const BOOM_INDEX_COLUMNS: FeatureColumn[] = [
  { key: "quarter", label: "季度", unit: "text", format: "text" },
  { key: "boom_index", label: "企业景气指数", unit: "count", format: "float2" },
  { key: "boom_yoy_pct", label: "同比", unit: "percent", format: "float2" },
  { key: "boom_mom_pct", label: "环比", unit: "percent", format: "float2" },
];

const CONFIDENCE_COLUMNS: FeatureColumn[] = [
  { key: "month", label: "月份", unit: "text", format: "text" },
  { key: "faith_index", label: "消费者信心指数", unit: "count", format: "float2" },
  { key: "faith_yoy_pct", label: "信心同比", unit: "percent", format: "float2" },
  { key: "faith_mom_pct", label: "信心环比", unit: "percent", format: "float2" },
  { key: "astis_index", label: "消费者满意指数", unit: "count", format: "float2" },
  { key: "astis_yoy_pct", label: "满意同比", unit: "percent", format: "float2" },
  { key: "astis_mom_pct", label: "满意环比", unit: "percent", format: "float2" },
  { key: "expect_index", label: "消费者预期指数", unit: "count", format: "float2" },
  { key: "expect_yoy_pct", label: "预期同比", unit: "percent", format: "float2" },
  { key: "expect_mom_pct", label: "预期环比", unit: "percent", format: "float2" },
];

const GOODS_INDEX_COLUMNS: FeatureColumn[] = [
  { key: "month", label: "月份", unit: "text", format: "text" },
  { key: "goods_index", label: "总指数", unit: "count", format: "float2" },
  { key: "goods_yoy_pct", label: "总同比", unit: "percent", format: "float2" },
  { key: "goods_mom_pct", label: "总环比", unit: "percent", format: "float2" },
  { key: "farm_index", label: "农产品", unit: "count", format: "float2" },
  { key: "farm_yoy_pct", label: "农产品同比", unit: "percent", format: "float2" },
  { key: "farm_mom_pct", label: "农产品环比", unit: "percent", format: "float2" },
  { key: "mineral_index", label: "矿产品", unit: "count", format: "float2" },
  { key: "mineral_yoy_pct", label: "矿产品同比", unit: "percent", format: "float2" },
  { key: "mineral_mom_pct", label: "矿产品环比", unit: "percent", format: "float2" },
  { key: "energy_index", label: "能源", unit: "count", format: "float2" },
  { key: "energy_yoy_pct", label: "能源同比", unit: "percent", format: "float2" },
  { key: "energy_mom_pct", label: "能源环比", unit: "percent", format: "float2" },
];

const FOREX_DEPOSIT_COLUMNS: FeatureColumn[] = [
  { key: "month", label: "月份", unit: "text", format: "text" },
  { key: "deposit", label: "当月新增(亿元)", unit: "亿元", format: "float2" },
  { key: "deposit_yoy_pct", label: "同比", unit: "percent", format: "float2" },
  { key: "deposit_mom_pct", label: "环比", unit: "percent", format: "float2" },
  { key: "deposit_balance", label: "存款余额(亿元)", unit: "亿元", format: "float2" },
];

const FOREX_LOAN_COLUMNS: FeatureColumn[] = [
  { key: "month", label: "月份", unit: "text", format: "text" },
  { key: "loan", label: "当月新增(亿美元)", unit: "亿元", format: "float2" },
  { key: "loan_yoy_pct", label: "同比", unit: "percent", format: "float2" },
  { key: "loan_mom_pct", label: "环比", unit: "percent", format: "float2" },
  { key: "loan_balance", label: "贷款余额(亿美元)", unit: "亿元", format: "float2" },
];

const FDI_COLUMNS: FeatureColumn[] = [
  { key: "year", label: "年份", unit: "text", format: "text" },
  { key: "actual_foreign", label: "当年实际使用(亿美元)", unit: "亿元", format: "float2" },
  { key: "actual_foreign_yoy_pct", label: "同比", unit: "percent", format: "float2" },
];

const HOUSE_PRICE_COLUMNS: FeatureColumn[] = [
  { key: "month", label: "月份", unit: "text", format: "text" },
  { key: "city", label: "城市", unit: "text", format: "text" },
  { key: "new_house_yoy_index", label: "新房同比指数", unit: "count", format: "float2" },
  { key: "new_house_mom_index", label: "新房环比指数", unit: "count", format: "float2" },
  { key: "second_house_yoy_index", label: "二手房同比指数", unit: "count", format: "float2" },
  { key: "second_house_mom_index", label: "二手房环比指数", unit: "count", format: "float2" },
];

const LPR_COLUMNS: FeatureColumn[] = [
  { key: "date", label: "日期", unit: "date", format: "date" },
  { key: "lpr_1y", label: "LPR_1Y(%)", unit: "percent", format: "float2" },
  { key: "lpr_5y", label: "LPR_5Y(%)", unit: "percent", format: "float2" },
  { key: "base_rate_1y", label: "贷款基准:1年内(%)", unit: "percent", format: "float2" },
  { key: "base_rate_5y", label: "贷款基准:5年以上(%)", unit: "percent", format: "float2" },
];

const TREASURY_YIELD_COLUMNS: FeatureColumn[] = [
  { key: "date", label: "日期", unit: "date", format: "date" },
  { key: "cn_2y", label: "中债2年(%)", unit: "percent", format: "float2" },
  { key: "cn_5y", label: "中债5年(%)", unit: "percent", format: "float2" },
  { key: "cn_10y", label: "中债10年(%)", unit: "percent", format: "float2" },
  { key: "cn_30y", label: "中债30年(%)", unit: "percent", format: "float2" },
  { key: "cn_10y_2y", label: "中债10Y-2Y(%)", unit: "percent", format: "float2" },
  { key: "us_2y", label: "美债2年(%)", unit: "percent", format: "float2" },
  { key: "us_5y", label: "美债5年(%)", unit: "percent", format: "float2" },
  { key: "us_10y", label: "美债10年(%)", unit: "percent", format: "float2" },
  { key: "us_30y", label: "美债30年(%)", unit: "percent", format: "float2" },
  { key: "us_10y_2y", label: "美债10Y-2Y(%)", unit: "percent", format: "float2" },
];

const OIL_PRICE_COLUMNS: FeatureColumn[] = [
  { key: "date", label: "调价日", unit: "date", format: "date" },
  { key: "city", label: "省份", unit: "text", format: "text" },
  { key: "gas89", label: "89#汽油(元/升)", unit: "count", format: "float2" },
  { key: "gas89_chg", label: "89#涨跌", unit: "count", format: "signed" },
  { key: "gas92", label: "92#汽油(元/升)", unit: "count", format: "float2" },
  { key: "gas92_chg", label: "92#涨跌", unit: "count", format: "signed" },
  { key: "gas95", label: "95#汽油(元/升)", unit: "count", format: "float2" },
  { key: "gas95_chg", label: "95#涨跌", unit: "count", format: "signed" },
  { key: "diesel0", label: "0#柴油(元/升)", unit: "count", format: "float2" },
  { key: "diesel0_chg", label: "0#涨跌", unit: "count", format: "signed" },
];

const OIL_ADJUST_COLUMNS: FeatureColumn[] = [
  { key: "date", label: "调价日期", unit: "date", format: "date" },
  { key: "gasoline", label: "汽油(元/吨)", unit: "count", format: "float2" },
  { key: "gasoline_chg", label: "汽油涨跌", unit: "count", format: "signed" },
  { key: "diesel", label: "柴油(元/吨)", unit: "count", format: "float2" },
  { key: "diesel_chg", label: "柴油涨跌", unit: "count", format: "signed" },
];

const PPI_COLUMNS: FeatureColumn[] = [
  { key: "month", label: "月份", unit: "text", format: "text" },
  { key: "ppi_index", label: "PPI 当月指数(上年同月=100)", unit: "count", format: "float2" },
  { key: "ppi_yoy_pct", label: "当月同比增长(%)", unit: "percent", format: "float2" },
  { key: "ppi_accumulate_index", label: "累计指数(上年同期=100)", unit: "count", format: "float2" },
];

const asItems = (data?: Record<string, unknown>): Record<string, unknown>[] =>
  Array.isArray((data as { items?: unknown })?.items)
    ? ((data as { items: Record<string, unknown>[] }).items)
    : [];

type MacroTab = "current" | "yoy" | "cumulative" | "cumulative_yoy";

const GDP_TABS: { key: MacroTab; label: string }[] = [
  { key: "current", label: "当期值" },
  { key: "yoy", label: "当期同比增长" },
  { key: "cumulative", label: "累计值" },
  { key: "cumulative_yoy", label: "累计同比增长" },
];

const MACRO_CATS = [
  "GDP", "就业保障", "居民生活", "财政收支", "物价指数",
  "景气指数", "工业经济", "消费", "投资", "对外经济",
  "银行货币", "证券保险", "运输邮电", "能源生产",
  "世界经济", "初级产品",
];

function fmtYi(v: number): string {
  if (!v) return "--";
  return v.toLocaleString("zh-CN", { maximumFractionDigits: 2 });
}

export default function MacroAnalysisPanel({
  data,
  rawMd,
  cpiData,
  pmiData,
  rrrData,
  creditData,
  supplyData,
  retailData,
  industrialData,
  investmentData,
  customsData,
  reservesData,
  fiscalIncomeData,
  taxData,
  boomIndexData,
  confidenceData,
  goodsIndexData,
  forexDepositData,
  forexLoanData,
  fdiData,
  housePriceData,
  lprData,
  treasuryYieldData,
  oilPriceData,
  oilAdjustData,
  ppiData,
}: Props) {
  const [selectedCat, setSelectedCat] = useState("GDP");
  const [gdpTab, setGdpTab] = useState<MacroTab>("current");
  const [structTab, setStructTab] = useState<"current" | "cumulative">("current");

  // Structured rendering
  if (data) {
    const gdp = data.gdp;
    const categories = data.categories?.categories ?? MACRO_CATS;

    return (
      <div className="h-full flex bg-[#0D1117]">
        {/* Left: category list */}
        <div className="w-[120px] flex-shrink-0 border-r border-[#1E222D] overflow-y-auto bg-[#131722]">
          <div className="px-2 py-1.5 text-[11px] text-[#787B86] font-medium border-b border-[#1E222D]">
            中国
          </div>
          {categories.map((cat: string) => (
            <button
              key={cat}
              onClick={() => setSelectedCat(cat)}
              className={`w-full text-left px-3 py-1 text-[11px] transition-colors ${
                selectedCat === cat
                  ? "bg-[#B71C1C] text-white font-medium"
                  : "text-[#D1D4DC] hover:bg-[#2A2E39]/50"
              }`}
            >
              {cat}
            </button>
          ))}
        </div>

        {/* Right: data area */}
        <div className="flex-1 min-w-0 flex flex-col overflow-y-auto">
          {/* GDP Trend Section */}
          <div className="border-b border-[#1E222D]">
            <div className="flex items-center justify-between px-3 py-1.5 bg-[#131722]">
              <span className="text-[12px] text-[#B71C1C] font-bold">国内生产总值趋势</span>
              <div className="flex items-center gap-0">
                {GDP_TABS.map((t) => (
                  <button
                    key={t.key}
                    onClick={() => setGdpTab(t.key)}
                    className={`px-2 py-0.5 text-[10px] transition-colors ${
                      gdpTab === t.key
                        ? "bg-[#B71C1C] text-white rounded"
                        : "text-[#787B86] hover:text-[#D1D4DC]"
                    }`}
                  >
                    {t.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Chart placeholder (TDX shows line chart) */}
            <div className="h-[180px] flex items-center justify-center text-[#4C525E] text-[11px] border-b border-[#1E222D]">
               国内生产总值趋势图（{gdpTab === "current" ? "当期值" : gdpTab === "yoy" ? "同比增长" : gdpTab === "cumulative" ? "累计值" : "累计同比增长"}）
              {gdp?.trend && gdp.trend.length > 0 && (
                <span className="ml-2">
                  最新：{fmtYi(gdp.trend[0].gdp)} 亿元
                </span>
              )}
            </div>

            {/* GDP data table */}
            {gdp?.trend && gdp.trend.length > 0 && (
              <div className="overflow-x-auto">
                <table className="w-full text-[10px] table-fixed">
                  <thead className="sticky top-0 bg-[#131722] z-10">
                    <tr className="border-b border-[#1E222D]">
                      <th className="w-[100px] text-left px-2 py-1 text-[#4C525E] font-medium">季度</th>
                      {gdp.trend.slice(0, 8).map((q: any, i: number) => (
                        <th key={i} className="text-right px-1 py-1 text-[#4C525E] font-medium">
                          {q.quarter}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    <tr className="border-b border-[#1E222D]/30">
                      <td className="px-2 py-1 text-[#B71C1C] font-medium">全国(亿元)</td>
                      {gdp.trend.slice(0, 8).map((q: any, i: number) => (
                        <td key={i} className="px-1 py-1 text-right tabular-nums text-[#B71C1C]">
                          {fmtYi(q.gdp)}
                        </td>
                      ))}
                    </tr>
                    <tr className="border-b border-[#1E222D]/30">
                      <td className="px-2 py-1 text-[#787B86]">第一产业(亿元)</td>
                      {gdp.trend.slice(0, 8).map((q: any, i: number) => (
                        <td key={i} className="px-1 py-1 text-right tabular-nums text-[#787B86]">
                          {fmtYi(q.primary)}
                        </td>
                      ))}
                    </tr>
                    <tr className="border-b border-[#1E222D]/30">
                      <td className="px-2 py-1 text-[#787B86]">第二产业(亿元)</td>
                      {gdp.trend.slice(0, 8).map((q: any, i: number) => (
                        <td key={i} className="px-1 py-1 text-right tabular-nums text-[#787B86]">
                          {fmtYi(q.secondary)}
                        </td>
                      ))}
                    </tr>
                    <tr className="border-b border-[#1E222D]/30">
                      <td className="px-2 py-1 text-[#787B86]">第三产业(亿元)</td>
                      {gdp.trend.slice(0, 8).map((q: any, i: number) => (
                        <td key={i} className="px-1 py-1 text-right tabular-nums text-[#787B86]">
                          {fmtYi(q.tertiary)}
                        </td>
                      ))}
                    </tr>
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* GDP Structure Section */}
          <div className="flex-1">
            <div className="flex items-center justify-between px-3 py-1.5 bg-[#131722]">
              <span className="text-[12px] text-[#B71C1C] font-bold">国内生产总值结构</span>
              <div className="flex items-center gap-0">
                {(["current", "cumulative"] as const).map((t) => (
                  <button
                    key={t}
                    onClick={() => setStructTab(t)}
                    className={`px-2 py-0.5 text-[10px] transition-colors ${
                      structTab === t
                        ? "bg-[#B71C1C] text-white rounded"
                        : "text-[#787B86] hover:text-[#D1D4DC]"
                    }`}
                  >
                    {t === "current" ? "当期占比" : "累计占比"}
                  </button>
                ))}
              </div>
            </div>

            {/* Structure chart placeholder */}
            <div className="h-[140px] flex items-center justify-center text-[#4C525E] text-[11px] border-b border-[#1E222D]">
              📊 国内生产总值结构图（第一/第二/第三产业占比）
            </div>

            {/* Structure data table */}
            {gdp?.structure && gdp.structure.length > 0 && (
              <div className="overflow-x-auto">
                <table className="w-full text-[10px] table-fixed">
                  <thead className="sticky top-0 bg-[#131722] z-10">
                    <tr className="border-b border-[#1E222D]">
                      <th className="w-[100px] text-left px-2 py-1 text-[#4C525E] font-medium">季度</th>
                      {gdp.structure.slice(0, 8).map((q: any, i: number) => (
                        <th key={i} className="text-right px-1 py-1 text-[#4C525E] font-medium">
                          {q.quarter}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    <tr className="border-b border-[#1E222D]/30">
                      <td className="px-2 py-1 text-[#B71C1C] font-medium">第一产业占比(%)</td>
                      {gdp.structure.slice(0, 8).map((q: any, i: number) => (
                        <td key={i} className="px-1 py-1 text-right tabular-nums text-[#B71C1C]">
                          {q.primary_pct?.toFixed(2) ?? "--"}
                        </td>
                      ))}
                    </tr>
                    <tr className="border-b border-[#1E222D]/30">
                      <td className="px-2 py-1 text-[#1565C0] font-medium">第二产业占比(%)</td>
                      {gdp.structure.slice(0, 8).map((q: any, i: number) => (
                        <td key={i} className="px-1 py-1 text-right tabular-nums text-[#1565C0]">
                          {q.secondary_pct?.toFixed(2) ?? "--"}
                        </td>
                      ))}
                    </tr>
                    <tr className="border-b border-[#1E222D]/30">
                      <td className="px-2 py-1 text-[#F57F17] font-medium">第三产业占比(%)</td>
                      {gdp.structure.slice(0, 8).map((q: any, i: number) => (
                        <td key={i} className="px-1 py-1 text-right tabular-nums text-[#F57F17]">
                          {q.tertiary_pct?.toFixed(2) ?? "--"}
                        </td>
                      ))}
                    </tr>
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* CPI / PMI（Phase 13 批次结构化数据，FeatureDataTable 渲染） */}
          {asItems(cpiData).length > 0 && (
            <div className="border-t border-[#1E222D]">
              <div className="px-3 py-1.5 bg-[#131722] text-[12px] text-[#B71C1C] font-bold">
                物价指数（CPI 月率）
              </div>
              <GenericDataTable
                columns={CPI_COLUMNS}
                rows={asItems(cpiData)}
                pageSize={12}
                className="max-h-[220px] overflow-y-auto"
              />
            </div>
          )}
          {asItems(pmiData).length > 0 && (
            <div className="border-t border-[#1E222D]">
              <div className="px-3 py-1.5 bg-[#131722] text-[12px] text-[#B71C1C] font-bold">
                景气指数（PMI）
              </div>
              <GenericDataTable
                columns={PMI_COLUMNS}
                rows={asItems(pmiData)}
                pageSize={12}
                className="max-h-[220px] overflow-y-auto"
              />
            </div>
          )}
          {asItems(rrrData).length > 0 && (
            <div className="border-t border-[#1E222D]">
              <div className="px-3 py-1.5 bg-[#131722] text-[12px] text-[#B71C1C] font-bold">
                银行货币（存款准备金率历次调整，东财央行口径）
              </div>
              <GenericDataTable
                columns={RRR_COLUMNS}
                rows={asItems(rrrData)}
                pageSize={12}
                className="max-h-[220px] overflow-y-auto"
              />
            </div>
          )}
          {asItems(creditData).length > 0 && (
            <div className="border-t border-[#1E222D]">
              <div className="px-3 py-1.5 bg-[#131722] text-[12px] text-[#B71C1C] font-bold">
                银行货币（新增人民币贷款，亿元）
              </div>
              <GenericDataTable
                columns={CREDIT_COLUMNS}
                rows={asItems(creditData)}
                pageSize={12}
                className="max-h-[220px] overflow-y-auto"
              />
            </div>
          )}
          {asItems(supplyData).length > 0 && (
            <div className="border-t border-[#1E222D]">
              <div className="px-3 py-1.5 bg-[#131722] text-[12px] text-[#B71C1C] font-bold">
                银行货币（货币供应量 M2/M1/M0，亿元）
              </div>
              <GenericDataTable
                columns={SUPPLY_COLUMNS}
                rows={asItems(supplyData)}
                pageSize={12}
                className="max-h-[220px] overflow-y-auto"
              />
            </div>
          )}
          {asItems(forexDepositData).length > 0 && (
            <div className="border-t border-[#1E222D]">
              <div className="px-3 py-1.5 bg-[#131722] text-[12px] text-[#B71C1C] font-bold">
                银行货币（本外币存款，亿元）
              </div>
              <GenericDataTable
                columns={FOREX_DEPOSIT_COLUMNS}
                rows={asItems(forexDepositData)}
                pageSize={12}
                className="max-h-[220px] overflow-y-auto"
              />
            </div>
          )}
          {asItems(forexLoanData).length > 0 && (
            <div className="border-t border-[#1E222D]">
              <div className="px-3 py-1.5 bg-[#131722] text-[12px] text-[#B71C1C] font-bold">
                银行货币（外汇贷款，亿美元）
              </div>
              <GenericDataTable
                columns={FOREX_LOAN_COLUMNS}
                rows={asItems(forexLoanData)}
                pageSize={12}
                className="max-h-[220px] overflow-y-auto"
              />
            </div>
          )}
          {asItems(retailData).length > 0 && (
            <div className="border-t border-[#1E222D]">
              <div className="px-3 py-1.5 bg-[#131722] text-[12px] text-[#B71C1C] font-bold">
                消费（社会消费品零售总额，亿元）
              </div>
              <GenericDataTable
                columns={RETAIL_COLUMNS}
                rows={asItems(retailData)}
                pageSize={12}
                className="max-h-[220px] overflow-y-auto"
              />
            </div>
          )}
          {asItems(industrialData).length > 0 && (
            <div className="border-t border-[#1E222D]">
              <div className="px-3 py-1.5 bg-[#131722] text-[12px] text-[#B71C1C] font-bold">
                工业经济（规模以上工业增加值增长，%）
              </div>
              <GenericDataTable
                columns={INDUSTRIAL_COLUMNS}
                rows={asItems(industrialData)}
                pageSize={12}
                className="max-h-[220px] overflow-y-auto"
              />
            </div>
          )}
          {asItems(investmentData).length > 0 && (
            <div className="border-t border-[#1E222D]">
              <div className="px-3 py-1.5 bg-[#131722] text-[12px] text-[#B71C1C] font-bold">
                投资（城镇固定资产投资，亿元）
              </div>
              <GenericDataTable
                columns={INVESTMENT_COLUMNS}
                rows={asItems(investmentData)}
                pageSize={12}
                className="max-h-[220px] overflow-y-auto"
              />
            </div>
          )}
          {asItems(customsData).length > 0 && (
            <div className="border-t border-[#1E222D]">
              <div className="px-3 py-1.5 bg-[#131722] text-[12px] text-[#B71C1C] font-bold">
                对外经济（海关进出口，亿美元）
              </div>
              <GenericDataTable
                columns={CUSTOMS_COLUMNS}
                rows={asItems(customsData)}
                pageSize={12}
                className="max-h-[220px] overflow-y-auto"
              />
            </div>
          )}
          {asItems(reservesData).length > 0 && (
            <div className="border-t border-[#1E222D]">
              <div className="px-3 py-1.5 bg-[#131722] text-[12px] text-[#B71C1C] font-bold">
                对外经济（外汇和黄金储备，亿美元）
              </div>
              <GenericDataTable
                columns={RESERVES_COLUMNS}
                rows={asItems(reservesData)}
                pageSize={12}
                className="max-h-[220px] overflow-y-auto"
              />
            </div>
          )}
          {asItems(fdiData).length > 0 && (
            <div className="border-t border-[#1E222D]">
              <div className="px-3 py-1.5 bg-[#131722] text-[12px] text-[#B71C1C] font-bold">
                对外经济（外商直接投资，亿美元）
              </div>
              <GenericDataTable
                columns={FDI_COLUMNS}
                rows={asItems(fdiData)}
                pageSize={12}
                className="max-h-[220px] overflow-y-auto"
              />
            </div>
          )}
          {asItems(housePriceData).length > 0 && (
            <div className="border-t border-[#1E222D]">
              <div className="px-3 py-1.5 bg-[#131722] text-[12px] text-[#B71C1C] font-bold">
                物价指数（70城住宅销售价格指数，同比=上年同月100 / 环比=上月100）
              </div>
              <GenericDataTable
                columns={HOUSE_PRICE_COLUMNS}
                rows={asItems(housePriceData)}
                pageSize={12}
                className="max-h-[220px] overflow-y-auto"
              />
            </div>
          )}
          {asItems(lprData).length > 0 && (
            <div className="border-t border-[#1E222D]">
              <div className="px-3 py-1.5 bg-[#131722] text-[12px] text-[#B71C1C] font-bold">
                银行货币（LPR 报价与贷款基准利率，%）
              </div>
              <GenericDataTable
                columns={LPR_COLUMNS}
                rows={asItems(lprData)}
                pageSize={12}
                className="max-h-[220px] overflow-y-auto"
              />
            </div>
          )}
          {asItems(treasuryYieldData).length > 0 && (
            <div className="border-t border-[#1E222D]">
              <div className="px-3 py-1.5 bg-[#131722] text-[12px] text-[#B71C1C] font-bold">
                对外经济（中美国债收益率，%）
              </div>
              <GenericDataTable
                columns={TREASURY_YIELD_COLUMNS}
                rows={asItems(treasuryYieldData)}
                pageSize={12}
                className="max-h-[220px] overflow-y-auto"
              />
            </div>
          )}
          {asItems(oilPriceData).length > 0 && (
            <div className="border-t border-[#1E222D]">
              <div className="px-3 py-1.5 bg-[#131722] text-[12px] text-[#B71C1C] font-bold">
                能源生产（全国各省成品油零售价，元/升）
              </div>
              <GenericDataTable
                columns={OIL_PRICE_COLUMNS}
                rows={asItems(oilPriceData)}
                pageSize={12}
                className="max-h-[220px] overflow-y-auto"
              />
            </div>
          )}
          {asItems(oilAdjustData).length > 0 && (
            <div className="border-t border-[#1E222D]">
              <div className="px-3 py-1.5 bg-[#131722] text-[12px] text-[#B71C1C] font-bold">
                能源生产（成品油调价历史，元/吨）
              </div>
              <GenericDataTable
                columns={OIL_ADJUST_COLUMNS}
                rows={asItems(oilAdjustData)}
                pageSize={12}
                className="max-h-[220px] overflow-y-auto"
              />
            </div>
          )}
          {asItems(ppiData).length > 0 && (
            <div className="border-t border-[#1E222D]">
              <div className="px-3 py-1.5 bg-[#131722] text-[12px] text-[#B71C1C] font-bold">
                物价指数（工业生产者出厂价格指数 PPI，统计局口径）
              </div>
              <GenericDataTable
                columns={PPI_COLUMNS}
                rows={asItems(ppiData)}
                pageSize={12}
                className="max-h-[220px] overflow-y-auto"
              />
            </div>
          )}
          {asItems(fiscalIncomeData).length > 0 && (
            <div className="border-t border-[#1E222D]">
              <div className="px-3 py-1.5 bg-[#131722] text-[12px] text-[#B71C1C] font-bold">
                财政收支（财政收入，亿元）
              </div>
              <GenericDataTable
                columns={FISCAL_INCOME_COLUMNS}
                rows={asItems(fiscalIncomeData)}
                pageSize={12}
                className="max-h-[220px] overflow-y-auto"
              />
            </div>
          )}
          {asItems(taxData).length > 0 && (
            <div className="border-t border-[#1E222D]">
              <div className="px-3 py-1.5 bg-[#131722] text-[12px] text-[#B71C1C] font-bold">
                财政收支（全国税收收入，亿元）
              </div>
              <GenericDataTable
                columns={TAX_COLUMNS}
                rows={asItems(taxData)}
                pageSize={12}
                className="max-h-[220px] overflow-y-auto"
              />
            </div>
          )}
          {asItems(boomIndexData).length > 0 && (
            <div className="border-t border-[#1E222D]">
              <div className="px-3 py-1.5 bg-[#131722] text-[12px] text-[#B71C1C] font-bold">
                景气指数（企业景气指数）
              </div>
              <GenericDataTable
                columns={BOOM_INDEX_COLUMNS}
                rows={asItems(boomIndexData)}
                pageSize={12}
                className="max-h-[220px] overflow-y-auto"
              />
            </div>
          )}
          {asItems(confidenceData).length > 0 && (
            <div className="border-t border-[#1E222D]">
              <div className="px-3 py-1.5 bg-[#131722] text-[12px] text-[#B71C1C] font-bold">
                景气指数（消费者信心指数）
              </div>
              <GenericDataTable
                columns={CONFIDENCE_COLUMNS}
                rows={asItems(confidenceData)}
                pageSize={12}
                className="max-h-[220px] overflow-y-auto"
              />
            </div>
          )}
          {asItems(goodsIndexData).length > 0 && (
            <div className="border-t border-[#1E222D]">
              <div className="px-3 py-1.5 bg-[#131722] text-[12px] text-[#B71C1C] font-bold">
                物价指数（企业商品价格指数）
              </div>
              <GenericDataTable
                columns={GOODS_INDEX_COLUMNS}
                rows={asItems(goodsIndexData)}
                pageSize={12}
                className="max-h-[220px] overflow-y-auto"
              />
            </div>
          )}

          {gdp?.timestamp && (
            <div className="text-[10px] text-[#4C525E] px-3 py-1 border-t border-[#1E222D]">
              {gdp.timestamp}
            </div>
          )}
        </div>
      </div>
    );
  }

  // Fallback
  if (rawMd) {
    return <MarkdownRenderer markdown={rawMd} className="p-3" />;
  }

  return (
    <div className="flex items-center justify-center h-full text-[#787B86] text-xs">
      加载中…
    </div>
  );
}
