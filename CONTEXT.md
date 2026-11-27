# TradingAgents（A股研究/看盘平台）— 领域词汇表

融合终端看盘（K线、指标、画线、选股、预警、模拟组合）与多智能体 LLM 研究辩论及交易回测的二合一 A 股平台。

## Language

**A股特色数据**:
平台按统一 `feature` 维度向前端与研究链路暴露的东财数据中心/F10/行情中心专有报表集合（注册于 `FEATURE_TABLE`）。
_Avoid_: 原始接口、杂项接口

**Feature**:
`POST /api/astock-features` 的唯一业务请求键，固定映射到特定后端抓取函数与结构化解析器。
_Avoid_: Endpoint、TabKey、Dataset

**结构化解析器（Structured Parser）**:
后端 `_parse_*` 函数族，将原始数据或 Markdown 转换为具备明确 `columns` 与 `rows` 类型的 JSON 载荷。
_Avoid_: Formatter、Adapter

**Passthrough**:
显式降级解析器 `_passthrough_parser`，仅透传 `kind=raw` 原始 Markdown 由前端 `MarkdownRenderer` 兜底展示。
_Avoid_: 默认解析器

**数据中心（Datacenter）**:
对标东方财富 `data.eastmoney.com` 的企业财报、股东、资金、龙虎榜与公司行动报表数据域。
_Avoid_: 行情中心

**Payload 契约**:
跨端统一的特征返回信封 `{kind, columns, rows, provenance}`（见 `tradingagents_api/feature_payload.py`）。
_Avoid_: 裸 dict、自定义返回体

**`kind=raw`**:
`Payload 契约` 中的技术债降级标记，表示尚未完成结构化解析、仅承载原始 Markdown 文本。
_Avoid_: `kind=table`、`kind=json`

**存储分工**:
低频报表缓存与 `data_history` 永久归档使用 PostgreSQL；分钟级高频行情时序使用 TDengine。
_Avoid_: 把高频分钟线写入 PG 或把低频报表写入 TDengine

## Related Records

- 2026-09-27 ~ 2026-10-02 各 Phase 交付流水与接口实测取证见 [`docs/DELIVERY_LOG.md`](docs/DELIVERY_LOG.md)。
- 2026-09-27 访谈决策、数据源基线与遗留工单状态见 [`docs/BASELINE_STATUS_AND_DECISIONS.md`](docs/BASELINE_STATUS_AND_DECISIONS.md)。
