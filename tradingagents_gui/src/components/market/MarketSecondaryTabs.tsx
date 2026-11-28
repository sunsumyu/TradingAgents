/**
 * MarketSecondaryTabs — 市场二级 Tab 面板聚合渲染器。
 *
 * 封装了除「行情(stocklist)」与「全景(overview)」之外的 46 个东财/通达信数据面板的渲染与状态。
 */

import { useState } from "react";
import type {
  AstockFeatureEnvelope,
  IpoDeclarationData,
  IpoListingData,
  InvestmentCalendarData,
  FundPurchaseData,
  IndustryChainData,
  IndustryDataOverview,
  MacroAnalysisData,
  FeatureColumn,
} from "../../lib/types";

import IpoCenterPanel from "../astock/IpoCenterPanel";
import MarginTradingPanel from "../astock/MarginTradingPanel";
import InvestmentCalendarPanel from "../astock/InvestmentCalendarPanel";
import BlockTradePanel from "../astock/BlockTradePanel";
import DividendBonusPanel from "../astock/DividendBonusPanel";
import EarningsForecastPanel from "../astock/EarningsForecastPanel";
import AnalystRatingPanel from "../astock/AnalystRatingPanel";
import ConsensusEstimatePanel from "../astock/ConsensusEstimatePanel";
import InstitutionalHoldPanel from "../astock/InstitutionalHoldPanel";
import FundFlowPanel from "../astock/FundFlowPanel";
import PledgePanel from "../astock/PledgePanel";
import BuybackPanel from "../astock/BuybackPanel";
import ConvertBondPanel from "../astock/ConvertBondPanel";
import FundDataPanel from "./FundDataPanel";
import IndustryChainPanel from "./IndustryChainPanel";
import IndustryDataPanel from "./IndustryDataPanel";
import MacroAnalysisPanel from "./MacroAnalysisPanel";
import { SeatActivityPanel, StockActivityPanel } from "./DragonActivityPanel";
import LhbStatPanel, { type LhbCycle } from "./LhbStatPanel";
import LhbSeatPanel, { type LhbSeatCycle } from "./LhbSeatPanel";
import MarginBoardIntervalPanel, {
  type MarginBoardType,
  type MarginIntervalType,
} from "./MarginBoardIntervalPanel";
import MarginMarketHistPanel, { type MarginMarketKey } from "./MarginMarketHistPanel";
import GlobalQuotesPanel from "./GlobalQuotesPanel";
import GlobalIndicesStrip from "./GlobalIndicesStrip";
import HolderChangeSummaryPanel, {
  type HolderChangeKind,
  type HolderChangePeriod,
} from "./HolderChangeSummaryPanel";
import MarketTablePanel from "./MarketTablePanel";
import FuturesPositionPanel from "./FuturesPositionPanel";
import ReferenceChangesPanel from "./ReferenceChangesPanel";
import HkIpoPanel from "./HkIpoPanel";
import GoodwillPanel from "./GoodwillPanel";
import RefinancePanel from "./RefinancePanel";
import InsiderChangePanel from "./InsiderChangePanel";
import MacroOverviewPanel from "./MacroOverviewPanel";
import EventsPanel from "./EventsPanel";
import WealthPanel from "./WealthPanel";
import OptionBillboardPanel from "./OptionBillboardPanel";
import LendingPanel from "./LendingPanel";
import SuspendResumePanel from "./SuspendResumePanel";
import StockInvestmentPanel from "./StockInvestmentPanel";
import LimitPoolPanel from "./LimitPoolPanel";
import StockCommentPanel from "./StockCommentPanel";
import IndexConstituentsPanel from "./IndexConstituentsPanel";
import ConcertedActionPanel from "./ConcertedActionPanel";
import HolderChangeRankPanel, {
  type RankKind,
  type RankDirection,
} from "./HolderChangeRankPanel";
import HsgtFlowPanel, { type HsgtView } from "./HsgtFlowPanel";
import HsgtHoldPanel, { type HsgtHoldView } from "./HsgtHoldPanel";
import InstHoldRankPanel, { type InstHoldOrgType } from "./InstHoldRankPanel";
import ShareLiftPanel, {
  type ShareLiftView,
  type ShareLiftPeriod,
  type ShareLiftMarket,
  type ShareLiftCycle,
} from "./ShareLiftPanel";
import HolderNumRankPanel, { type HolderNumOrder } from "./HolderNumRankPanel";
import IpoYieldPanel, { type IpoYieldOrder } from "./IpoYieldPanel";
import NationalHoldPanel, { type NationalHoldView } from "./NationalHoldPanel";
import MarkdownRenderer from "../shared/Markdown";
import DataSourceNotice from "./DataSourceNotice";

const NAME_CHANGE_COLUMNS: FeatureColumn[] = [
  { key: "change_date", label: "变更日期", unit: "date", format: "date" },
  { key: "code", label: "证券代码", unit: "text", format: "text" },
  { key: "name", label: "证券简称", unit: "text", format: "text" },
  { key: "before", label: "变更前", unit: "text", format: "text" },
  { key: "after", label: "变更后", unit: "text", format: "text" },
];

const ST_CHANGE_COLUMNS: FeatureColumn[] = [
  { key: "change_date", label: "变更日期", unit: "date", format: "date" },
  { key: "code", label: "证券代码", unit: "text", format: "text" },
  { key: "name", label: "证券简称", unit: "text", format: "text" },
  { key: "before", label: "变更前", unit: "text", format: "text" },
  { key: "after", label: "变更后", unit: "text", format: "text" },
  { key: "direction", label: "方向", unit: "text", format: "text" },
];

const SURVEY_INTERACTION_COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "industry", label: "所属行业", unit: "text", format: "text" },
  { key: "last_survey_date", label: "最新调研日", unit: "date", format: "date" },
  { key: "survey_1m", label: "近一月调研", unit: "count", format: "int" },
  { key: "survey_3m", label: "近三月调研", unit: "count", format: "int" },
  { key: "survey_6m", label: "近半年调研", unit: "count", format: "int" },
  { key: "inst_1m", label: "近一月机构", unit: "count", format: "int" },
  { key: "inst_3m", label: "近三月机构", unit: "count", format: "int" },
  { key: "inst_6m", label: "近半年机构", unit: "count", format: "int" },
  { key: "price", label: "最新价", unit: "元", format: "float2" },
  { key: "change_pct", label: "涨跌幅", unit: "percent", format: "float2" },
];

const ORG_SURVEY_COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "org", label: "调研机构", unit: "text", format: "text" },
  { key: "org_type", label: "机构类型", unit: "text", format: "text" },
  { key: "survey_date", label: "调研日期", unit: "date", format: "date" },
  { key: "notice_date", label: "公告日期", unit: "date", format: "date" },
  { key: "receive_way", label: "接待方式", unit: "text", format: "text" },
  { key: "receive_place", label: "接待地点", unit: "text", format: "text" },
];

const MARKET_STATS_SCALE_COLUMNS: FeatureColumn[] = [
  { key: "exchange", label: "交易所", unit: "text", format: "text" },
  { key: "listed_stocks", label: "上市股票数", unit: "count", format: "int" },
  { key: "listed_companies", label: "上市公司数", unit: "count", format: "int" },
  { key: "market_cap_yi", label: "市价总值(亿)", unit: "亿元", format: "float2" },
  { key: "float_cap_yi", label: "流通市值(亿)", unit: "亿元", format: "float2" },
  { key: "float_shares_yi", label: "流通股本(亿股)", unit: "亿股", format: "float2" },
  { key: "pe_avg", label: "平均市盈率", unit: "ratio", format: "float2" },
  { key: "pe_star", label: "科创板市盈率", unit: "ratio", format: "float2" },
];

const MARKET_STATS_TURNOVER_COLUMNS: FeatureColumn[] = [
  { key: "market", label: "市场", unit: "text", format: "text" },
  { key: "variety", label: "品种", unit: "text", format: "text" },
  { key: "count", label: "数量", unit: "count", format: "int" },
  { key: "amount_yi", label: "成交金额(亿)", unit: "亿元", format: "float2" },
];

const MARKET_STATS_INVESTORS_COLUMNS: FeatureColumn[] = [
  { key: "month", label: "月份", unit: "text", format: "text" },
  { key: "new_investors_wan", label: "新增投资者(万)", unit: "count", format: "float2" },
  { key: "total_investors_wan", label: "期末总量(万)", unit: "count", format: "float2" },
  { key: "a_account_wan", label: "A股账户(万)", unit: "count", format: "float2" },
  { key: "total_cap_yi", label: "沪深总市值(亿)", unit: "亿元", format: "float2" },
  { key: "avg_cap_wan", label: "户均市值(万)", unit: "万元", format: "float2" },
];

const STOCK_TRADE_STATISTIC_COLUMNS: FeatureColumn[] = [
  { key: "month", label: "月份", unit: "text", format: "text" },
  { key: "sh_shares", label: "沪总股本(亿股)", unit: "亿股", format: "float2" },
  { key: "sh_market_cap", label: "沪总市值(亿元)", unit: "亿元", format: "float2" },
  { key: "sh_deal_amount", label: "沪成交额(亿元)", unit: "亿元", format: "float2" },
  { key: "sh_volume", label: "沪成交量(亿股)", unit: "亿股", format: "float2" },
  { key: "sh_high", label: "沪最高", unit: "count", format: "float2" },
  { key: "sh_low", label: "沪最低", unit: "count", format: "float2" },
  { key: "sz_shares", label: "深总股本(亿股)", unit: "亿股", format: "float2" },
  { key: "sz_market_cap", label: "深总市值(亿元)", unit: "亿元", format: "float2" },
  { key: "sz_deal_amount", label: "深成交额(亿元)", unit: "亿元", format: "float2" },
  { key: "sz_volume", label: "深成交量(亿股)", unit: "亿股", format: "float2" },
  { key: "sz_high", label: "深最高", unit: "count", format: "float2" },
  { key: "sz_low", label: "深最低", unit: "count", format: "float2" },
];

export interface MarketSecondaryTabsProps {
  activeTab: string;
  globalCache: Map<string, AstockFeatureEnvelope>;
  fetchGlobalFeatureParams: (feature: string, params: Record<string, unknown>) => void;
}

export default function MarketSecondaryTabs({
  activeTab,
  globalCache,
  fetchGlobalFeatureParams,
}: MarketSecondaryTabsProps) {
  // 下沉各子面板局部筛选状态，彻底脱离顶级页面
  const [indexType, setIndexType] = useState(1);
  const [changeKind, setChangeKind] = useState<RankKind>("shareholder");
  const [changeDir, setChangeDir] = useState<RankDirection>("increase");
  const [changePeriod, setChangePeriod] = useState("1");
  const [hsgtView, setHsgtView] = useState<HsgtView>("history");
  const [hsgtChannel, setHsgtChannel] = useState("north");
  const [hsgtPeriod, setHsgtPeriod] = useState("d");
  const [nhView, setNhView] = useState<NationalHoldView>("summary");
  const [hsgHoldView, setHsgHoldView] = useState<HsgtHoldView>("board");
  const [hsgBoardType, setHsgBoardType] = useState("industry");
  const [hsgChannel, setHsgChannel] = useState("hgt");
  const [instOrgType, setInstOrgType] = useState<InstHoldOrgType>("fund");
  const [liftView, setLiftView] = useState<ShareLiftView>("detail");
  const [liftPeriod, setLiftPeriod] = useState<ShareLiftPeriod>("day");
  const [liftMarket, setLiftMarket] = useState<ShareLiftMarket>("all");
  const [liftCycle, setLiftCycle] = useState<ShareLiftCycle>("month");
  const [lhbCycle, setLhbCycle] = useState<LhbCycle>("04");
  const [lhbSeatCycle, setLhbSeatCycle] = useState<LhbSeatCycle>("04");
  const [marginInterval, setMarginInterval] = useState<MarginIntervalType>("3日");
  const [marginBoard, setMarginBoard] = useState<MarginBoardType>("行业");
  const [marginHistMarket, setMarginHistMarket] = useState<MarginMarketKey>("sh");
  const [hcSummaryKind, setHcSummaryKind] = useState<HolderChangeKind>("shareholder");
  const [hcSummaryPeriod, setHcSummaryPeriod] = useState<HolderChangePeriod>("day");
  const [boardHistKind, setBoardHistKind] = useState<"industry" | "concept">("industry");
  const [boardHistName, setBoardHistName] = useState("半导体");
  const [hnOrder, setHnOrder] = useState<HolderNumOrder>("concentrate");
  const [iyOrder, setIyOrder] = useState<IpoYieldOrder>("date");

  // 数据便捷提取
  const declEnv = globalCache.get("ipo_declaration");
  const listEnv = globalCache.get("ipo_listing");
  const marginDetailEnv = globalCache.get("margin_detail");
  const marginStatEnv = globalCache.get("margin_market_stat");
  const marginIndustryEnv = globalCache.get("margin_industry");
  const calendarEnv = globalCache.get("investment_calendar");
  const seatEnv = globalCache.get("seat_activity");
  const stockActEnv = globalCache.get("stock_activity");
  const dividendEnv = globalCache.get("dividend_bonus");
  const analystEnv = globalCache.get("analyst_rating");
  const consensusEnv = globalCache.get("consensus_estimate");
  const instHoldEnv = globalCache.get("institutional_hold");
  const fundPurchaseEnv = globalCache.get("fund_purchase");
  const chainCatsEnv = globalCache.get("industry_chain_categories");
  const chainChainsEnv = globalCache.get("industry_chain_chains");
  const industryListEnv = globalCache.get("industry_list");
  const industryCommodityEnv = globalCache.get("industry_commodity");
  const macroGdpEnv = globalCache.get("macro_gdp");
  const macroCpiEnv = globalCache.get("macro_cpi");
  const macroPmiEnv = globalCache.get("macro_pmi");
  const macroRrrEnv = globalCache.get("macro_rrr");
  const macroCreditEnv = globalCache.get("macro_credit");
  const macroSupplyEnv = globalCache.get("macro_supply");
  const macroRetailEnv = globalCache.get("macro_retail");
  const macroIndustrialEnv = globalCache.get("macro_industrial");
  const macroInvestmentEnv = globalCache.get("macro_investment");
  const macroCustomsEnv = globalCache.get("macro_customs");
  const macroReservesEnv = globalCache.get("macro_reserves");
  const macroFiscalIncomeEnv = globalCache.get("macro_fiscal_income");
  const macroTaxEnv = globalCache.get("macro_tax");
  const macroBoomIndexEnv = globalCache.get("macro_boom_index");
  const macroConfidenceEnv = globalCache.get("macro_consumer_confidence");
  const macroGoodsIndexEnv = globalCache.get("macro_goods_index");
  const macroForexDepositEnv = globalCache.get("macro_forex_deposit");
  const macroForexLoanEnv = globalCache.get("macro_forex_loan");
  const macroFdiEnv = globalCache.get("macro_fdi");
  const macroHousePriceEnv = globalCache.get("macro_house_price");
  const macroLprEnv = globalCache.get("macro_lpr");
  const macroTreasuryYieldEnv = globalCache.get("macro_treasury_yield");
  const macroOilPriceEnv = globalCache.get("macro_oil_price");
  const macroOilAdjustEnv = globalCache.get("macro_oil_adjust");
  const macroPpiEnv = globalCache.get("macro_ppi");

  return (
    <>
      {activeTab === "ipo" && (
        <IpoCenterPanel
          declarationData={declEnv?.data as unknown as IpoDeclarationData}
          listingData={listEnv?.data as unknown as IpoListingData}
          declarationMd={declEnv?.raw_md ?? ""}
          listingMd={listEnv?.raw_md ?? ""}
        />
      )}

      {activeTab === "margin" && (
        <div className="h-full flex flex-col">
          <div className="flex-1 min-h-0">
            <MarginTradingPanel
              data={marginDetailEnv?.data}
              rawMd={marginDetailEnv?.raw_md ?? ""}
              feature="margin_detail"
            />
          </div>
          <div className="h-[200px] border-t border-[#1E222D]">
            <MarginTradingPanel
              data={marginStatEnv?.data}
              rawMd={marginStatEnv?.raw_md ?? ""}
              feature="margin_market_stat"
            />
          </div>
          <div className="flex-1 min-h-0 border-t border-[#1E222D]">
            <MarginTradingPanel
              data={marginIndustryEnv?.data}
              rawMd={marginIndustryEnv?.raw_md ?? ""}
              feature="margin_industry"
            />
          </div>
          <div className="flex-1 min-h-0 border-t border-[#1E222D]">
            <MarginBoardIntervalPanel
              data={globalCache.get("margin_board_interval")?.data}
              rawMd={globalCache.get("margin_board_interval")?.raw_md ?? ""}
              intervalType={marginInterval}
              boardType={marginBoard}
              onIntervalChange={(v) => {
                setMarginInterval(v);
                fetchGlobalFeatureParams("margin_board_interval", {
                  interval_type: v,
                  board_type: marginBoard,
                });
              }}
              onBoardTypeChange={(v) => {
                setMarginBoard(v);
                fetchGlobalFeatureParams("margin_board_interval", {
                  interval_type: marginInterval,
                  board_type: v,
                });
              }}
            />
          </div>
          <div className="flex-1 min-h-0 border-t border-[#1E222D]">
            <MarginMarketHistPanel
              data={globalCache.get("margin_market_hist")?.data}
              rawMd={globalCache.get("margin_market_hist")?.raw_md ?? ""}
              market={marginHistMarket}
              onMarketChange={(m) => {
                setMarginHistMarket(m);
                fetchGlobalFeatureParams("margin_market_hist", { market: m });
              }}
            />
          </div>
        </div>
      )}

      {activeTab === "calendar" && (
        calendarEnv ? (
          <InvestmentCalendarPanel
            data={calendarEnv.data as unknown as InvestmentCalendarData}
            rawMd={calendarEnv.raw_md ?? ""}
          />
        ) : (
          <div className="flex items-center justify-center h-full text-[#787B86] text-xs">加载中…</div>
        )
      )}

      {activeTab === "dragon" && (
        <div className="h-full flex flex-col">
          <div className="flex-1 min-h-0 border-b border-[#1E222D]">
            <SeatActivityPanel
              data={seatEnv?.data as Record<string, unknown> | undefined}
              rawMd={seatEnv?.raw_md ?? ""}
            />
          </div>
          <div className="flex-1 min-h-0">
            <StockActivityPanel
              data={stockActEnv?.data as Record<string, unknown> | undefined}
              rawMd={stockActEnv?.raw_md ?? ""}
            />
          </div>
        </div>
      )}

      {activeTab === "lhbstats" && (
        <div className="h-full min-h-0">
          <LhbStatPanel
            daily={globalCache.get("lhb_org_daily")?.data}
            dailyRawMd={globalCache.get("lhb_org_daily")?.raw_md ?? ""}
            seat={globalCache.get("lhb_org_seat")?.data}
            seatRawMd={globalCache.get("lhb_org_seat")?.raw_md ?? ""}
            stockStat={globalCache.get("lhb_stock_statistic")?.data}
            stockStatRawMd={globalCache.get("lhb_stock_statistic")?.raw_md ?? ""}
            cycle={lhbCycle}
            onCycleChange={(c) => {
              setLhbCycle(c);
              fetchGlobalFeatureParams("lhb_org_seat", { cycle: c });
              fetchGlobalFeatureParams("lhb_stock_statistic", { cycle: c });
            }}
          />
        </div>
      )}

      {activeTab === "lhbb" && (
        <div className="h-full min-h-0">
          <LhbSeatPanel
            daily={globalCache.get("lhb_seat_daily")?.data}
            dailyRawMd={globalCache.get("lhb_seat_daily")?.raw_md ?? ""}
            statistic={globalCache.get("lhb_seat_statistic")?.data}
            statisticRawMd={globalCache.get("lhb_seat_statistic")?.raw_md ?? ""}
            seatReturn={globalCache.get("lhb_seat_return")?.data}
            seatReturnRawMd={globalCache.get("lhb_seat_return")?.raw_md ?? ""}
            cycle={lhbSeatCycle}
            onCycleChange={(c) => {
              setLhbSeatCycle(c);
              fetchGlobalFeatureParams("lhb_seat_statistic", { cycle: c });
              fetchGlobalFeatureParams("lhb_seat_return", { cycle: c });
            }}
          />
        </div>
      )}

      {activeTab === "block_trade" && (
        <div className="h-full flex flex-col">
          <div className="flex-1 min-h-0 border-b border-[#1E222D]">
            <BlockTradePanel
              data={globalCache.get("block_trade_detail")?.data}
              rawMd={globalCache.get("block_trade_detail")?.raw_md ?? ""}
            />
          </div>
          <div className="flex-1 min-h-0 border-b border-[#1E222D]">
            <BlockTradePanel
              data={globalCache.get("block_trade_industry")?.data}
              rawMd={globalCache.get("block_trade_industry")?.raw_md ?? ""}
            />
          </div>
          <div className="flex-1 min-h-0">
            <BlockTradePanel
              data={globalCache.get("block_trade_market_stat")?.data}
              rawMd={globalCache.get("block_trade_market_stat")?.raw_md ?? ""}
            />
          </div>
        </div>
      )}

      {activeTab === "dividend" && (
        <div className="h-full min-h-0">
          <DividendBonusPanel data={dividendEnv?.data} rawMd={dividendEnv?.raw_md ?? ""} />
        </div>
      )}

      {activeTab === "earnings" && (
        <div className="h-full flex flex-col">
          <div className="flex-1 min-h-0 border-b border-[#1E222D]">
            <EarningsForecastPanel
              data={globalCache.get("earnings_forecast")?.data}
              rawMd={globalCache.get("earnings_forecast")?.raw_md ?? ""}
            />
          </div>
          <div className="flex-1 min-h-0">
            <EarningsForecastPanel
              data={globalCache.get("earnings_express")?.data}
              rawMd={globalCache.get("earnings_express")?.raw_md ?? ""}
            />
          </div>
        </div>
      )}

      {activeTab === "analyst" && (
        <div className="h-full flex flex-col">
          <div className="flex-1 min-h-0 border-b border-[#1E222D]">
            <AnalystRatingPanel data={analystEnv?.data} rawMd={analystEnv?.raw_md ?? ""} />
          </div>
          <div className="flex-1 min-h-0">
            <ConsensusEstimatePanel
              data={consensusEnv?.data}
              rawMd={consensusEnv?.raw_md ?? ""}
              ticker="000000"
            />
          </div>
        </div>
      )}

      {activeTab === "institutional" && (
        <div className="h-full min-h-0">
          <InstitutionalHoldPanel data={instHoldEnv?.data} rawMd={instHoldEnv?.raw_md ?? ""} />
        </div>
      )}

      {activeTab === "fundflow" && (
        <div className="h-full min-h-0">
          <FundFlowPanel
            industry={globalCache.get("industry_fund_flow")?.data}
            industryRawMd={globalCache.get("industry_fund_flow")?.raw_md ?? ""}
            concept={globalCache.get("concept_fund_flow")?.data}
            conceptRawMd={globalCache.get("concept_fund_flow")?.raw_md ?? ""}
            market={globalCache.get("market_fund_flow_hist")?.data}
            marketRawMd={globalCache.get("market_fund_flow_hist")?.raw_md ?? ""}
            stock={globalCache.get("stock_fund_flow_rank")?.data}
            stockRawMd={globalCache.get("stock_fund_flow_rank")?.raw_md ?? ""}
            boardHist={globalCache.get("board_fund_flow_hist")?.data}
            boardHistRawMd={globalCache.get("board_fund_flow_hist")?.raw_md ?? ""}
            boardHistKind={boardHistKind}
            boardHistName={boardHistName}
            onBoardHistKindChange={(k) => {
              setBoardHistKind(k);
              fetchGlobalFeatureParams("board_fund_flow_hist", { kind: k, board: boardHistName });
            }}
            onBoardHistNameChange={(name) => {
              setBoardHistName(name);
              fetchGlobalFeatureParams("board_fund_flow_hist", { kind: boardHistKind, board: name });
            }}
          />
        </div>
      )}

      {activeTab === "pledge" && (
        <div className="h-full min-h-0">
          <PledgePanel
            market={globalCache.get("pledge_market")?.data}
            marketRawMd={globalCache.get("pledge_market")?.raw_md ?? ""}
            industry={globalCache.get("pledge_industry")?.data}
            industryRawMd={globalCache.get("pledge_industry")?.raw_md ?? ""}
            stock={globalCache.get("pledge_stock")?.data}
            stockRawMd={globalCache.get("pledge_stock")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "buyback" && (
        <div className="h-full min-h-0">
          <BuybackPanel
            data={globalCache.get("buyback")?.data}
            rawMd={globalCache.get("buyback")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "insider" && (
        <div className="h-full min-h-0">
          <InsiderChangePanel
            data={globalCache.get("insider_change_chart")?.data}
            rawMd={globalCache.get("insider_change_chart")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "convert" && (
        <div className="h-full min-h-0">
          <ConvertBondPanel
            data={globalCache.get("convert_bond_list")?.data}
            rawMd={globalCache.get("convert_bond_list")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "goodwill" && (
        <div className="h-full min-h-0">
          <GoodwillPanel
            market={globalCache.get("goodwill_market")?.data}
            marketRawMd={globalCache.get("goodwill_market")?.raw_md ?? ""}
            industry={globalCache.get("goodwill_industry")?.data}
            industryRawMd={globalCache.get("goodwill_industry")?.raw_md ?? ""}
            stock={globalCache.get("goodwill_stock")?.data}
            stockRawMd={globalCache.get("goodwill_stock")?.raw_md ?? ""}
            predict={globalCache.get("goodwill_predict")?.data}
            predictRawMd={globalCache.get("goodwill_predict")?.raw_md ?? ""}
            meeting={globalCache.get("shareholder_meeting")?.data}
            meetingRawMd={globalCache.get("shareholder_meeting")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "refinance" && (
        <div className="h-full min-h-0">
          <RefinancePanel
            seo={globalCache.get("seo_detail")?.data}
            seoRawMd={globalCache.get("seo_detail")?.raw_md ?? ""}
            rights={globalCache.get("rights_issue")?.data}
            rightsRawMd={globalCache.get("rights_issue")?.raw_md ?? ""}
            valuation={globalCache.get("valuation_analysis")?.data}
            valuationRawMd={globalCache.get("valuation_analysis")?.raw_md ?? ""}
            executive={globalCache.get("executive_hold")?.data}
            executiveRawMd={globalCache.get("executive_hold")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "events" && (
        <div className="h-full min-h-0">
          <EventsPanel
            contract={globalCache.get("major_contract")?.data}
            contractRawMd={globalCache.get("major_contract")?.raw_md ?? ""}
            mna={globalCache.get("mna_activity")?.data}
            mnaRawMd={globalCache.get("mna_activity")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "wealth" && (
        <div className="h-full min-h-0">
          <WealthPanel
            mgmt={globalCache.get("wealth_mgmt")?.data}
            mgmtRawMd={globalCache.get("wealth_mgmt")?.raw_md ?? ""}
            stat={globalCache.get("wealth_mgmt_stat")?.data}
            statRawMd={globalCache.get("wealth_mgmt_stat")?.raw_md ?? ""}
            disclosure={globalCache.get("disclosure_appoint")?.data}
            disclosureRawMd={globalCache.get("disclosure_appoint")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "options" && (
        <div className="h-full min-h-0">
          <OptionBillboardPanel
            data={globalCache.get("option_billboard")?.data}
            rawMd={globalCache.get("option_billboard")?.raw_md ?? ""}
            relatedTradeData={globalCache.get("related_trade")?.data}
            relatedTradeRawMd={globalCache.get("related_trade")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "lending" && (
        <div className="h-full min-h-0">
          <LendingPanel
            monthly={globalCache.get("lending_monthly")?.data}
            monthlyRawMd={globalCache.get("lending_monthly")?.raw_md ?? ""}
            rate={globalCache.get("lending_rate")?.data}
            rateRawMd={globalCache.get("lending_rate")?.raw_md ?? ""}
            detail={globalCache.get("lending_detail")?.data}
            detailRawMd={globalCache.get("lending_detail")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "suspend" && (
        <div className="h-full flex flex-col">
          <div className="flex-1 min-h-0 border-b border-[#1E222D]">
            <SuspendResumePanel
              data={globalCache.get("suspend_resume")?.data}
              rawMd={globalCache.get("suspend_resume")?.raw_md ?? ""}
            />
          </div>
          <div className="flex-1 min-h-0">
            <StockInvestmentPanel
              data={globalCache.get("stock_investment")?.data}
              rawMd={globalCache.get("stock_investment")?.raw_md ?? ""}
            />
          </div>
        </div>
      )}

      {activeTab === "invest" && (
        <div className="h-full min-h-0">
          <StockInvestmentPanel
            data={globalCache.get("stock_investment")?.data}
            rawMd={globalCache.get("stock_investment")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "limitpool" && (
        <div className="h-full min-h-0">
          <LimitPoolPanel
            zt={globalCache.get("zt_pool")?.data}
            ztRawMd={globalCache.get("zt_pool")?.raw_md ?? ""}
            dt={globalCache.get("dt_pool")?.data}
            dtRawMd={globalCache.get("dt_pool")?.raw_md ?? ""}
            zb={globalCache.get("zb_pool")?.data}
            zbRawMd={globalCache.get("zb_pool")?.raw_md ?? ""}
            qs={globalCache.get("qs_pool")?.data}
            qsRawMd={globalCache.get("qs_pool")?.raw_md ?? ""}
            cx={globalCache.get("cx_pool")?.data}
            cxRawMd={globalCache.get("cx_pool")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "stockcomment" && (
        <div className="h-full min-h-0">
          <StockCommentPanel
            data={globalCache.get("stock_comment")?.data}
            rawMd={globalCache.get("stock_comment")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "indexconst" && (
        <div className="h-full min-h-0">
          <IndexConstituentsPanel
            data={globalCache.get("index_constituents")?.data}
            rawMd={globalCache.get("index_constituents")?.raw_md ?? ""}
            indexType={indexType}
            onIndexChange={(nextType) => {
              setIndexType(nextType);
              fetchGlobalFeatureParams("index_constituents", { index: nextType, page_size: 2000 });
            }}
          />
        </div>
      )}

      {activeTab === "concerted" && (
        <div className="h-full min-h-0">
          <ConcertedActionPanel
            data={globalCache.get("concerted_action")?.data}
            rawMd={globalCache.get("concerted_action")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "changerank" && (
        <div className="h-full flex flex-col">
          <div className="h-[260px] min-h-0 border-b border-[#1E222D]">
            <HolderChangeSummaryPanel
              data={globalCache.get("holder_change_summary")?.data}
              rawMd={globalCache.get("holder_change_summary")?.raw_md ?? ""}
              kind={hcSummaryKind}
              period={hcSummaryPeriod}
              onKindChange={(k) => {
                setHcSummaryKind(k);
                fetchGlobalFeatureParams("holder_change_summary", {
                  kind: k,
                  period: hcSummaryPeriod,
                });
              }}
              onPeriodChange={(p) => {
                setHcSummaryPeriod(p);
                fetchGlobalFeatureParams("holder_change_summary", {
                  kind: hcSummaryKind,
                  period: p,
                });
              }}
            />
          </div>
          <div className="flex-1 min-h-0">
            <HolderChangeRankPanel
              data={globalCache.get("holder_change_rank")?.data}
              rawMd={globalCache.get("holder_change_rank")?.raw_md ?? ""}
              kind={changeKind}
              direction={changeDir}
              period={changePeriod}
              onKindChange={(k) => {
                setChangeKind(k);
                fetchGlobalFeatureParams("holder_change_rank", {
                  kind: k,
                  direction: changeDir,
                  period: changePeriod,
                });
              }}
              onDirectionChange={(d) => {
                setChangeDir(d);
                fetchGlobalFeatureParams("holder_change_rank", {
                  kind: changeKind,
                  direction: d,
                  period: changePeriod,
                });
              }}
              onPeriodChange={(p) => {
                setChangePeriod(p);
                fetchGlobalFeatureParams("holder_change_rank", {
                  kind: changeKind,
                  direction: changeDir,
                  period: p,
                });
              }}
            />
          </div>
        </div>
      )}

      {activeTab === "hsgt" && (
        <div className="h-full min-h-0">
          <HsgtFlowPanel
            data={globalCache.get("hsgt_flow")?.data}
            rawMd={globalCache.get("hsgt_flow")?.raw_md ?? ""}
            view={hsgtView}
            channel={hsgtChannel}
            period={hsgtPeriod}
            onViewChange={(v) => {
              setHsgtView(v);
              fetchGlobalFeatureParams("hsgt_flow", {
                view: v,
                channel: hsgtChannel,
                period: hsgtPeriod,
              });
            }}
            onChannelChange={(c) => {
              setHsgtChannel(c);
              fetchGlobalFeatureParams("hsgt_flow", {
                view: hsgtView,
                channel: c,
                period: hsgtPeriod,
              });
            }}
            onPeriodChange={(p) => {
              setHsgtPeriod(p);
              fetchGlobalFeatureParams("hsgt_flow", {
                view: hsgtView,
                channel: hsgtChannel,
                period: p,
              });
            }}
          />
        </div>
      )}

      {activeTab === "nationalhold" && (
        <div className="h-full min-h-0">
          <NationalHoldPanel
            data={globalCache.get("national_hold")?.data}
            rawMd={globalCache.get("national_hold")?.raw_md ?? ""}
            view={nhView}
            onViewChange={(v) => {
              setNhView(v);
              fetchGlobalFeatureParams("national_hold", { view: v });
            }}
          />
        </div>
      )}

      {activeTab === "hsghold" && (
        <div className="h-full min-h-0">
          <HsgtHoldPanel
            data={globalCache.get("hsgt_hold")?.data}
            rawMd={globalCache.get("hsgt_hold")?.raw_md ?? ""}
            view={hsgHoldView}
            boardType={hsgBoardType}
            channel={hsgChannel}
            onViewChange={(v) => {
              // 切视图时通道/板块类型需重置为该视图的默认值（各视图选项集不同）
              const defaultOpt =
                v === "board"
                  ? "industry"
                  : v === "north"
                  ? "hgt"
                  : v === "org"
                  ? "north"
                  : "002";
              setHsgHoldView(v);
              if (v === "board") setHsgBoardType(defaultOpt);
              else setHsgChannel(defaultOpt);
              fetchGlobalFeatureParams(
                "hsgt_hold",
                v === "board"
                  ? { view: v, board_type: defaultOpt }
                  : { view: v, channel: defaultOpt },
              );
            }}
            onBoardTypeChange={(bt) => {
              setHsgBoardType(bt);
              fetchGlobalFeatureParams("hsgt_hold", {
                view: hsgHoldView,
                board_type: bt,
              });
            }}
            onChannelChange={(c) => {
              setHsgChannel(c);
              fetchGlobalFeatureParams("hsgt_hold", {
                view: hsgHoldView,
                channel: c,
              });
            }}
          />
        </div>
      )}

      {activeTab === "insthold" && (
        <div className="h-full min-h-0">
          <InstHoldRankPanel
            data={globalCache.get("inst_hold_rank")?.data}
            rawMd={globalCache.get("inst_hold_rank")?.raw_md ?? ""}
            orgType={instOrgType}
            onOrgTypeChange={(ot) => {
              setInstOrgType(ot);
              fetchGlobalFeatureParams("inst_hold_rank", { org_type: ot });
            }}
          />
        </div>
      )}

      {activeTab === "sharelift" && (
        <div className="h-full min-h-0">
          <ShareLiftPanel
            data={globalCache.get("share_lift")?.data}
            rawMd={globalCache.get("share_lift")?.raw_md ?? ""}
            view={liftView}
            period={liftPeriod}
            market={liftMarket}
            cycle={liftCycle}
            onViewChange={(v) => {
              setLiftView(v);
              fetchGlobalFeatureParams("share_lift", {
                view: v,
                period: liftPeriod,
                market: liftMarket,
                cycle: liftCycle,
              });
            }}
            onPeriodChange={(p) => {
              setLiftPeriod(p);
              fetchGlobalFeatureParams("share_lift", {
                view: "calendar",
                period: p,
                market: liftMarket,
              });
            }}
            onMarketChange={(m) => {
              setLiftMarket(m);
              fetchGlobalFeatureParams("share_lift", {
                view: "calendar",
                period: liftPeriod,
                market: m,
              });
            }}
            onCycleChange={(c) => {
              setLiftCycle(c);
              fetchGlobalFeatureParams("share_lift", {
                view: "summary",
                cycle: c,
              });
            }}
          />
        </div>
      )}

      {activeTab === "holdernum" && (
        <div className="h-full min-h-0">
          <HolderNumRankPanel
            data={globalCache.get("holder_num_rank")?.data}
            rawMd={globalCache.get("holder_num_rank")?.raw_md ?? ""}
            order={hnOrder}
            onOrderChange={(o) => {
              setHnOrder(o);
              fetchGlobalFeatureParams("holder_num_rank", { order: o });
            }}
          />
        </div>
      )}

      {activeTab === "ipoyield" && (
        <div className="h-full min-h-0">
          <IpoYieldPanel
            data={globalCache.get("ipo_yield")?.data}
            rawMd={globalCache.get("ipo_yield")?.raw_md ?? ""}
            order={iyOrder}
            onOrderChange={(o) => {
              setIyOrder(o);
              fetchGlobalFeatureParams("ipo_yield", { order: o });
            }}
          />
        </div>
      )}

      {activeTab === "survey" && (
        <div className="h-full min-h-0">
          <MarketTablePanel
            rawMd={globalCache.get("survey_interaction")?.raw_md ?? ""}
            tables={[
              {
                title: "调研互动（机构调研统计）",
                accent: "#E040FB",
                items:
                  (globalCache.get("survey_interaction")?.data as Record<string, unknown>)
                    ?.items as Record<string, unknown>[] ?? [],
                columns: SURVEY_INTERACTION_COLUMNS,
              },
              {
                title: "机构调研明细（东财 RPT_ORG_SURVEY）",
                accent: "#AB47BC",
                items:
                  (globalCache.get("org_survey")?.data as Record<string, unknown>)
                    ?.items as Record<string, unknown>[] ?? [],
                columns: ORG_SURVEY_COLUMNS,
              },
            ]}
          />
        </div>
      )}

      {activeTab === "reference" && (
        <div className="h-full flex flex-col">
          <div className="flex-1 min-h-0 border-b border-[#1E222D] flex flex-col">
            <DataSourceNotice kind="partial">
              数据源：深交所-名称变更（简称变更 7482 行 / 全称变更 1762 行，已实测）。仅覆盖深市证券，沪市更名不在该源中。
            </DataSourceNotice>
            <div className="flex-1 min-h-0">
              <ReferenceChangesPanel
                title="公司更名记录"
                accent="#2962FF"
                columns={NAME_CHANGE_COLUMNS}
                data={globalCache.get("company_name_changes")?.data}
                rawMd={globalCache.get("company_name_changes")?.raw_md ?? ""}
              />
            </div>
          </div>
          <div className="flex-1 min-h-0 flex flex-col">
            <DataSourceNotice kind="partial">
              ST 变更由深交所简称变更记录派生（变更后含 ST → 实施，变更前含 → 撤销）。仅覆盖深市证券；沪市 ST 变更不在该源中。
            </DataSourceNotice>
            <div className="flex-1 min-h-0">
              <ReferenceChangesPanel
                title="实施 / 撤销 ST"
                accent="#FF9800"
                columns={ST_CHANGE_COLUMNS}
                data={globalCache.get("st_changes")?.data}
                rawMd={globalCache.get("st_changes")?.raw_md ?? ""}
              />
            </div>
          </div>
        </div>
      )}

      {activeTab === "neeq" && (
        <div className="h-full overflow-y-auto">
          <DataSourceNotice kind="unavailable">
            三板异常交易暂无公开 API 数据源（东财 datacenter 已探测无对应 reportName）。
          </DataSourceNotice>
          {globalCache.get("neeq_abnormal_trade")?.raw_md ? (
            <MarkdownRenderer markdown={globalCache.get("neeq_abnormal_trade")!.raw_md} className="p-3" />
          ) : (
            <div className="flex items-center justify-center h-full text-[#787B86] text-xs">加载中…</div>
          )}
        </div>
      )}

      {activeTab === "futures" && (
        <div className="h-full min-h-0">
          <FuturesPositionPanel
            data={globalCache.get("futures_position")?.data}
            rawMd={globalCache.get("futures_position")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "hk" && (
        <div className="h-full flex flex-col">
          <GlobalIndicesStrip />
          <div className="flex-1 min-h-0 border-b border-[#1E222D]">
            <GlobalQuotesPanel market="hk" />
          </div>
          <div className="h-[280px] min-h-0 flex-shrink-0">
            <HkIpoPanel
              data={globalCache.get("hk_ipo")?.data}
              rawMd={globalCache.get("hk_ipo")?.raw_md ?? ""}
            />
          </div>
        </div>
      )}

      {activeTab === "us" && (
        <div className="h-full flex flex-col">
          <GlobalIndicesStrip />
          <div className="flex-1 min-h-0">
            <GlobalQuotesPanel market="us" />
          </div>
          <div className="h-[120px] min-h-0 flex-shrink-0 border-t border-[#1E222D] overflow-y-auto">
            <DataSourceNotice kind="unavailable">
              美股 IPO 暂无公开 API 数据源（东财 datacenter 已探测无对应 reportName）。
            </DataSourceNotice>
          </div>
        </div>
      )}

      {activeTab === "stats" && (
        <div className="h-full min-h-0">
          <MarketTablePanel
            rawMd={globalCache.get("market_statistics")?.raw_md ?? ""}
            tables={[
              {
                title: "市场规模统计",
                accent: "#2962FF",
                items:
                  ((globalCache.get("market_statistics")?.data as Record<string, unknown>)
                    ?.scale as Record<string, unknown>)?.items as Record<string, unknown>[] ?? [],
                columns: MARKET_STATS_SCALE_COLUMNS,
              },
              {
                title: "成交概况（品种分类）",
                accent: "#26A69A",
                items:
                  ((globalCache.get("market_statistics")?.data as Record<string, unknown>)
                    ?.turnover as Record<string, unknown>)?.items as Record<string, unknown>[] ?? [],
                columns: MARKET_STATS_TURNOVER_COLUMNS,
              },
              {
                title: "投资者情况（中国结算月度）",
                accent: "#FF9800",
                items:
                  ((globalCache.get("market_statistics")?.data as Record<string, unknown>)
                    ?.investors as Record<string, unknown>)?.items as Record<string, unknown>[] ?? [],
                columns: MARKET_STATS_INVESTORS_COLUMNS,
              },
              {
                title: "全国股票交易统计（东财，沪深两市月度）",
                accent: "#E91E63",
                items:
                  ((globalCache.get("stock_trade_statistic")?.data as Record<string, unknown>)
                    ?.items as Record<string, unknown>[]) ?? [],
                columns: STOCK_TRADE_STATISTIC_COLUMNS,
              },
            ]}
          />
        </div>
      )}

      {activeTab === "fund" && (
        <FundDataPanel
          data={
            fundPurchaseEnv
              ? (fundPurchaseEnv.data as unknown as FundPurchaseData)
              : undefined
          }
          rawMd={fundPurchaseEnv?.raw_md ?? ""}
          announcementData={globalCache.get("fund_announcement")?.data}
          announcementRawMd={globalCache.get("fund_announcement")?.raw_md ?? ""}
          scaleData={globalCache.get("fund_scale")?.data}
          scaleRawMd={globalCache.get("fund_scale")?.raw_md ?? ""}
          openInfoData={globalCache.get("fund_open_info")?.data}
          openInfoRawMd={globalCache.get("fund_open_info")?.raw_md ?? ""}
        />
      )}

      {activeTab === "chain" && (
        <IndustryChainPanel
          data={
            chainCatsEnv || chainChainsEnv
              ? ({
                  categories: chainCatsEnv?.data,
                  chains: chainChainsEnv?.data,
                } as unknown as IndustryChainData)
              : undefined
          }
          rawMd={chainCatsEnv?.raw_md ?? chainChainsEnv?.raw_md ?? ""}
        />
      )}

      {activeTab === "industry" && (
        <IndustryDataPanel
          data={
            industryListEnv || industryCommodityEnv
              ? ({
                  list: industryListEnv?.data,
                  commodity: industryCommodityEnv?.data,
                } as unknown as IndustryDataOverview)
              : undefined
          }
          rawMd={industryListEnv?.raw_md ?? industryCommodityEnv?.raw_md ?? ""}
        />
      )}

      {activeTab === "macro" && (
        <>
          <div className="h-[180px] flex-shrink-0 min-h-0">
            <MacroOverviewPanel
              data={globalCache.get("macro_overview")?.data}
              rawMd={globalCache.get("macro_overview")?.raw_md ?? ""}
            />
          </div>
          <div className="flex-1 min-h-0">
            <MacroAnalysisPanel
              data={macroGdpEnv?.data as unknown as MacroAnalysisData}
              rawMd={macroGdpEnv?.raw_md ?? ""}
              cpiData={macroCpiEnv?.data}
              pmiData={macroPmiEnv?.data}
              rrrData={macroRrrEnv?.data}
              creditData={macroCreditEnv?.data}
              supplyData={macroSupplyEnv?.data}
              retailData={macroRetailEnv?.data}
              industrialData={macroIndustrialEnv?.data}
              investmentData={macroInvestmentEnv?.data}
              customsData={macroCustomsEnv?.data}
              reservesData={macroReservesEnv?.data}
              fiscalIncomeData={macroFiscalIncomeEnv?.data}
              taxData={macroTaxEnv?.data}
              boomIndexData={macroBoomIndexEnv?.data}
              confidenceData={macroConfidenceEnv?.data}
              goodsIndexData={macroGoodsIndexEnv?.data}
              forexDepositData={macroForexDepositEnv?.data}
              forexLoanData={macroForexLoanEnv?.data}
              fdiData={macroFdiEnv?.data}
              housePriceData={macroHousePriceEnv?.data}
              lprData={macroLprEnv?.data}
              treasuryYieldData={macroTreasuryYieldEnv?.data}
              oilPriceData={macroOilPriceEnv?.data}
              oilAdjustData={macroOilAdjustEnv?.data}
              ppiData={macroPpiEnv?.data}
            />
          </div>
        </>
      )}
    </>
  );
}
