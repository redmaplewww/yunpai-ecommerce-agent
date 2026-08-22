# 电商一体机现场数据接口接入手册

> 版本：2026-08-20 现场版
> 代码分支：`feature/workspace-agent-pr11-pr12`
> 当前代码：`90c76c4ebd526f433af559e63fab08328caee1c8`
> 本手册依据：当前源码、运行实例 `http://127.0.0.1:8092` 的 `/openapi.json`、运行数据库只读盘点，以及 `DATABASE_INTEGRATION_GUIDE.md` 的接入约束整理。

## 1. 先看结论

| 项目 | 当前状态 | 现场含义 |
|---|---|---|
| 应用服务 | 已在本机 `127.0.0.1:8092` 运行 | 可做本地接口联调；不是外网可访问地址 |
| LLM | 已接入 GLM 配置并通过独立探针 | 只负责 Agent/分析生成，不等于电商数据已接通 |
| Connector 框架 | 已实现统一协议 | 可承载 API、ERP、只读数据库、Webhook、轮询接入 |
| 已注册真实 Connector | 0 个 | 当前没有真实淘宝、ERP 或客户数据库连接 |
| 已注册虚拟 Connector | `virtual_taobao` 1 个 | 只能产生本地固定虚拟数据，不能证明平台接通 |
| 客户数据库 DSN | 未实现 | 当前配置没有 MySQL/PostgreSQL/SQL Server/Oracle 连接参数 |
| 只读数据工作台 | 已有查询、证据、映射、对账、行问题查看接口 | 当前没有通用的真实文件上传/导入 POST 接口 |
| 内部业务库 | `agent.sqlite3` | 保存归一化业务事实、审计、同步、工作台数据 |
| LangGraph 状态库 | `checkpoints.sqlite3` | 保存 Agent 检查点，不是客户电商主库 |
| 淘宝客服通道 | 路由和状态机已存在 | 是否可用取决于淘宝授权、机器人资格、回调和生产凭据 |

现场不要把以下三件事混为一谈：

1. `/health` 返回正常，只说明一体机服务进程健康。
2. `virtual_taobao` 测试返回成功，只说明本地虚拟适配器正常。
3. 只有真实 Connector 的 `test_connection`、全量/增量同步、字段证据、幂等和回读验收全部通过，才算客户数据接入完成。

## 2. 数据流总览

```text
客户淘宝/天猫/ERP/OMS/WMS/财务系统/只读数据库/CSV
        │
        │  客户授权的 API、Webhook、VPN/专线只读库或受控文件
        ▼
客户专用 Connector + 字段映射 + 租户/店铺绑定
        │
        │  PullRecord / 游标 / 来源版本 / 证据
        ▼
OperationsService 归一化与幂等写入
        │
        ├── agent.sqlite3：业务事实、同步记录、审计、客服工作台
        ├── checkpoints.sqlite3：Agent/LangGraph 检查点
        └── API / 管理后台 / Agent / 预测 / 分析 / 人工接管
```

设计边界：外部系统连接只由 Connector 持有；领域服务只接收归一化后的业务事实；Agent 只读取当前租户、当前店铺范围内的事实，不直接打开客户数据库连接，也不执行聊天内容拼出来的 SQL。

## 3. 服务入口、鉴权和健康检查

### 3.1 服务级入口

| 方法 | 路径 | 用途 | 现场检查 |
|---|---|---|---|
| GET | `/health` | 进程、数据库、模型状态摘要 | 首个检查点；不能替代数据接通验证 |
| GET | `/ready` | 就绪状态 | 验证服务是否接受请求 |
| GET | `/openapi.json` | 当前运行版本的完整接口和 Schema | 现场以此为最终路由清单 |
| GET | `/v1/modules` | 已注册业务模块 | 核对部署源码与运行实例一致 |

### 3.2 鉴权

生产默认需要：

- 业务客户端请求：`X-Client-Id`、`X-Client-Key`、`X-Subject-Id`。
- 管理接口请求：`X-Admin-Id`、`X-Admin-Key`。
- 业务数据按 `tenant_id` 隔离；店铺级查询通常再传 `store_id`。
- 客户密钥、LLM Key、淘宝 App Secret、数据库密码、CA 私钥不能写进本手册、源码或聊天记录。

当前本地部署为便于管理后台联调关闭了管理员鉴权，并且仅绑定 loopback。现场如果改成局域网或公网访问，必须重新启用管理员鉴权、配置正式租户和密钥、增加 TLS/反向代理和访问控制；不能直接复用本机免密状态。

## 4. Connector 统一数据接口

源码协议位于 `src/ecommerce_agent/connectors/base.py`。每一个真实数据源都应实现同一组能力：

| 能力 | 作用 | 真实接入要求 |
|---|---|---|
| `capabilities()` | 声明资源、读写模式、动作、幂等和回读能力 | `virtual=false`，明确资源白名单和权限 |
| `test_connection()` | 无副作用地检查授权、网络、版本和最小查询 | 不能用写操作代替连接测试 |
| `pull(PullRequest)` | 按资源和游标拉取一批数据 | 需要限流、分页、超时、重试和来源时间 |
| `verify_webhook(headers, body)` | 校验签名、事件、店铺、重放 | 验签失败必须拒绝入库 |
| `execute(ExternalAction)` | 执行外部写操作 | 初期建议 `actions=[]`，先完成只读接入 |
| `verify(action, result)` | 用回执/回读确认外部写入 | 不能把“请求已发出”当成业务成功 |

### 4.1 Connector 能力目录

| 方法 | 路径 | 请求/返回要点 | 当前结果 |
|---|---|---|---|
| GET | `/v1/connectors/catalog` | 返回 `connector_id`、`virtual`、`resources`、`modes`、actions、权限 | 当前只有 `virtual_taobao` |
| POST | `/v1/connectors/{connector_id}/test` | 无请求体；返回 `ok`、`mode`、`detail` | `virtual_taobao` 为 `mode=virtual` |
| POST | `/v1/connectors/{connector_id}/sync` | `{resource,cursor?,limit?}`，`limit` 为 1-500 | 对已注册 Connector 做归一化同步 |
| POST | `/v1/connectors/{connector_id}/webhook` | 原始请求体 + 平台签名头 | Connector 自己验签；当前虚拟适配器支持虚拟签名 |
| POST | `/v1/connectors/{connector_id}/actions` | `{action,idempotency_key,payload,dry_run}` | 当前只会执行虚拟动作；真实写回尚未接通 |

### 4.2 PullRecord 标准契约

```json
{
  "source_id": "客户系统中的稳定主键",
  "source_version": "客户系统中的更新时间或版本号",
  "occurred_at": "2026-08-20T10:00:00+08:00",
  "payload": {
    "tenant_id": "由连接配置绑定，不从聊天内容推断",
    "store_id": "客户店铺稳定标识",
    "...": "资源对应的归一化字段"
  }
}
```

批次还必须返回 `connector_id`、`resource`、`records`、`next_cursor`、`has_more`、`data_as_of`。

版本和幂等规则：

- 同一 `source_id` 的新版本覆盖旧事实；旧版本不能回写覆盖新版本。
- 同一版本、同一内容重复提交必须幂等。
- 同一版本但内容不同，必须记录冲突，不得静默覆盖。
- 游标只在整批成功归一化并写入后推进。
- 增量查询优先使用 `(updated_at, stable_primary_key)` 组合键和高水位线，不使用不稳定的 `OFFSET`。
- 删除/下架必须有明确的状态或删除标记，不能用“本次没拉到”推断删除。

## 5. 当前已注册 Connector 的真实能力

### `virtual_taobao`

- `virtual=true`，显示名“淘宝虚拟接口”，能力版本 `1.2`。
- 资源：`catalog`、`orders`、`inventory`、`competitor_price`、`listing_revision`、`traffic_metrics`。
- 模式：`read`、`write`、`webhook`、`polling`。
- 虚拟动作：`send_customer_message`、`update_safety_stock_buffer`。
- 支持虚拟 dry-run、虚拟幂等、虚拟回读。
- `test_connection` 的明确结果是：本地虚拟接口可用，不访问淘宝或任何外部系统。

因此它适合验证：接口形状、游标、归一化、幂等、页面展示和 Agent 消费链路；不适合验证：客户店铺授权、真实库存、真实订单、真实价格、真实客服消息或真实写回。

## 6. 各业务模块的数据接入地图

状态含义：

- **已具备内部接口**：可以向当前一体机内部业务库写入/读取，但不代表已连接客户源。
- **虚拟可演示**：只能使用本地固定数据或模拟回执。
- **待真实 Connector**：现场需要确定来源、授权、字段映射并开发/配置适配器。
- **需平台授权**：路由存在，但能否通取决于第三方平台资质、回调和凭据。

| 模块 | 业务事实 | 当前内部入口 | 当前状态 | 现场需要带回 |
|---|---|---|---|---|
| 商品/目录 | SPU、SKU、标题、状态、价格、属性 | `POST/GET /v1/catalog/items`；Connector `resource=catalog` | 内部接口 + 虚拟演示；待真实商品源 | 店铺、商品/SKU 主键、上下架、价格、规格、图片/类目是否需要 |
| 库存 | 仓库、可用/在库、预占、在途、日销 | `POST/GET /v1/inventory/balances`、`GET /v1/inventory/risks`；Connector `resource=inventory` | 内部接口 + 虚拟演示；待 ERP/WMS/平台源 | 仓库和 SKU 对照、库存口径、锁定/预占口径、更新时间、是否允许写安全库存 |
| 订单 | 订单状态、支付、金额、买家脱敏引用、订单行 | `POST/GET /v1/orders`、`GET /v1/orders/{order_id}/history`；Connector `resource=orders` | 内部接口 + 虚拟演示；待真实订单源 | 订单主键、状态枚举、订单行、金额币种、下单/更新时间、脱敏规则 |
| 物流/售后 | 承运商、单号脱敏、轨迹、退款/售后单 | 当前订单 PullRecord 可携带 `logistics`/`after_sales`；独立规范化仍需补齐 | 依赖订单源和专用 normalizer | 物流接口或 ERP 字段、售后状态、退款金额、时间线、隐私范围 |
| 竞品 | 竞品匹配、价格观测、告警、信号、监控 | `/v1/competitive/*` | 内部读写接口；外部采集源未绑定 | 合法来源、商品匹配键、价格/促销/时间、采集频率和合规边界 |
| 营销 | 投放表现、内容草稿、诊断 | `/v1/marketing/performance`、`/content-drafts`、`/diagnosis` | 内部接口；广告平台源未绑定 | 平台账户、计划/单元/素材 ID、曝光点击转化消耗和币种 |
| 财务 | 费用、结算单、利润、对账任务 | `/v1/finance/expenses`、`/statements`、`/profit`、`/reconciliation/*` | 内部接口；财务/结算源未绑定 | 结算周期、订单/退款/佣金/物流费映射、金额精度、对账主键 |
| 统一指标 | 指标目录、查询、摘要 | `/v1/metrics/catalog`、`/query`、`/summary` | 读取归一化事实；指标源由上游模块提供 | 指标口径、时区、统计粒度、延迟和重算范围 |
| 需求预测/补货 | 需求、策略、预测、库存计划、风险 | `/v1/forecasting/*` | 消费商品/订单/库存事实；不是外部数据连接 | 历史销量跨度、缺货/促销标记、仓库约束、计划是否只读 |
| 流量实验 | 素材、实验、假设、指标、版本、洞察 | `/v1/traffic-lab/*` | 内部实验台；流量平台未绑定 | 流量平台导出字段、实验窗口、SKU/素材 ID、指标定义 |
| 运营助手 | 数据集、记录、文案、报表分析 | `/v1/ops-assistant/datasets/import`、`/records`、`/reports/analysis` | 有数据集导入/记录接口；不等于客户库直连 | 文件格式、字段字典、敏感字段、导入批次和回滚要求 |
| 淘宝客服 | 会话、消息、草稿、发送、外部 outbox | `/v1/integrations/taobao/*` | 路由和状态机存在；需淘宝授权/机器人资格 | App/机器人授权、回调地址、店铺、消息权限、人工接管规则 |
| 人工接管 | 队列、操作员、排班、handoff、派单 | `/v1/handoffs/*` | 内部工作流 | 人员、队列、SLA、值班、谁可发送外部消息 |
| 知识/SOP/评测 | 知识库、SOP、QA、VOC、发布审核 | `/v1/admin/knowledge*` 及相关管理接口 | 内部内容与治理 | 业务知识、版本、审核人、发布周期、知识来源和有效期 |
| 只读数据工作台 | 导入记录、行问题、字段证据、映射、对账、readiness | `/v1/readonly-data/*` | 查询和 demo 装载已有；真实导入链路待客户化 | 数据集来源、导入方式、字段映射、抽样证据、错误处理 |
| 虚拟门店/仿真 | 虚拟门店数据装载和运行 | `GET /v1/simulations/virtual-store`、`POST /v1/simulations/virtual-store/load`、`POST /v1/simulations/virtual-store/run` | 仅演示/测试；预置装载默认不加载客服会话、不触发外部写入 | 不作为客户生产数据验收依据 |

## 7. 按模块的接口目录

下面是当前运行实例中与业务数据、数据导入、数据同步和 Agent 消费直接相关的路由目录。方法和路径以当前 `/openapi.json` 为准；具体请求体、枚举和响应字段不要凭记忆手写，现场联调时从 OpenAPI Schema 生成客户端或查看 Swagger。

### 7.1 连接器和核心业务事实

```text
GET   /v1/modules
GET   /v1/connectors/catalog
POST  /v1/connectors/{connector_id}/test
POST  /v1/connectors/{connector_id}/sync
POST  /v1/connectors/{connector_id}/webhook
POST  /v1/connectors/{connector_id}/actions

POST/GET /v1/catalog/items
POST/GET /v1/inventory/balances
GET      /v1/inventory/risks
POST/GET /v1/orders
GET      /v1/orders/{order_id}/history
```

### 7.2 竞品、营销、财务和指标

```text
POST/GET /v1/competitive/matches
GET      /v1/competitive/matches/{match_id}
POST     /v1/competitive/matches/{match_id}/transition
POST/GET /v1/competitive/observations
POST/GET /v1/competitive/signals
GET      /v1/competitive/alerts
POST     /v1/competitive/alerts/{alert_id}/transition
PUT/GET  /v1/competitive/monitors
POST     /v1/competitive/monitors/{monitor_id}/evaluate
POST     /v1/competitive/monitors/evaluate-all
GET      /v1/competitive/overview
GET      /v1/competitive/analysis
GET      /v1/competitive/quality
GET      /v1/competitive/reports/analysis

POST/GET /v1/marketing/performance
POST/GET /v1/marketing/content-drafts
POST     /v1/marketing/diagnosis

POST/GET /v1/finance/expenses
POST/GET /v1/finance/statements
POST     /v1/finance/profit
GET      /v1/finance/reconciliation/tasks
POST     /v1/finance/reconciliation/run
POST     /v1/finance/reconciliation/tasks/{task_id}/transition

GET      /v1/metrics/catalog
POST     /v1/metrics/query
GET      /v1/metrics/summary
```

### 7.3 预测、流量实验和运营助手

```text
GET      /v1/forecasting/demand
POST     /v1/forecasting/demand/rebuild
PUT      /v1/forecasting/policies/{sku_id}
POST     /v1/forecasting/runs
GET      /v1/forecasting/runs/{run_id}
GET      /v1/forecasting/skus/{sku_id}/backtest
GET      /v1/forecasting/skus/{sku_id}/forecast
GET      /v1/forecasting/skus/{sku_id}/inventory-plan
GET      /v1/forecasting/risks

POST     /v1/traffic-lab/assets
POST     /v1/traffic-lab/experiments
GET      /v1/traffic-lab/experiments/{experiment_id}
POST     /v1/traffic-lab/experiments/{experiment_id}/windows
POST     /v1/traffic-lab/experiments/{experiment_id}/transition
POST     /v1/traffic-lab/experiments/{experiment_id}/analyze
GET      /v1/traffic-lab/experiments/{experiment_id}/analysis
POST     /v1/traffic-lab/hypotheses
POST     /v1/traffic-lab/metrics/import
POST/GET /v1/traffic-lab/revisions
GET      /v1/traffic-lab/items/{sku_id}/insights

POST     /v1/ops-assistant/datasets/import
POST/GET /v1/ops-assistant/records
POST     /v1/ops-assistant/copywriting/generate
POST     /v1/ops-assistant/copywriting/regenerate
POST     /v1/ops-assistant/reports/analysis
```

### 7.4 只读工作台、客服和 Agent

```text
GET  /v1/readonly-data/readiness
GET  /v1/readonly-data/imports
GET  /v1/readonly-data/row-issues
GET  /v1/readonly-data/field-evidence
GET  /v1/readonly-data/mappings
GET  /v1/readonly-data/reconciliations
GET  /v1/readonly-data/demo
POST /v1/readonly-data/demo/load       # 仅装载内置演示夹具

GET  /v1/simulations/virtual-store
POST /v1/simulations/virtual-store/load # 只装载预置数据，不运行全套验收
POST /v1/simulations/virtual-store/run  # 装载并运行跨模块仿真

GET  /v1/integrations/taobao/capabilities
POST /v1/integrations/taobao/authorize
GET  /v1/integrations/taobao/oauth/callback
POST /v1/integrations/taobao/qimen
GET/POST /v1/integrations/taobao/chatrobot/subscription
GET  /v1/integrations/taobao/conversations
GET  /v1/integrations/taobao/conversations/{conversation_id}
POST /v1/integrations/taobao/conversations/{conversation_id}/messages
POST /v1/integrations/taobao/conversations/{conversation_id}/ownership
POST /v1/integrations/taobao/conversations/{conversation_id}/reply-drafts
PATCH /v1/integrations/taobao/conversations/{conversation_id}/reply-drafts/{draft_id}
POST /v1/integrations/taobao/conversations/{conversation_id}/reply-drafts/{draft_id}/send
GET  /v1/integrations/taobao/outbox
POST /v1/integrations/taobao/outbox/run
POST /v1/integrations/taobao/outbox/{outbox_id}/reconcile
GET  /v1/integrations/taobao/outbox/summary
GET  /v1/integrations/taobao/agent-jobs
GET  /v1/integrations/taobao/agent-jobs/{job_id}
POST /v1/integrations/taobao/agent-jobs/run
GET  /v1/integrations/taobao/agent-jobs/summary

POST /v1/chat
POST /v1/chat/stream
POST /v1/chat/sessions
GET/DELETE /v1/chat/sessions/{session_id}
GET/POST /v1/chat/sessions/{session_id}/messages
POST /v1/admin/workspace/chat/stream
POST /v1/admin/workspace/conversations/{conversation_id}/chat/stream
```

### 7.5 人工接管和调度

```text
GET  /v1/handoffs
GET  /v1/handoffs/{handoff_id}
GET  /v1/handoffs/{handoff_id}/history
POST /v1/handoffs/{handoff_id}/claim
POST /v1/handoffs/{handoff_id}/reassign
POST /v1/handoffs/{handoff_id}/escalate
POST /v1/handoffs/{handoff_id}/transition
POST /v1/handoffs/{handoff_id}/notes
POST /v1/handoffs/{handoff_id}/assign-best
GET  /v1/handoffs/operators
GET/PUT /v1/handoffs/operators/{operator_id}
POST /v1/handoffs/operators/{operator_id}/heartbeat
POST /v1/handoffs/operators/{operator_id}/presence
POST /v1/handoffs/operators/{operator_id}/presence-sessions
GET/POST /v1/handoffs/operators/{operator_id}/shifts
POST /v1/handoffs/dispatch/run
GET  /v1/handoffs/dispatch/jobs
GET  /v1/handoffs/dispatch/alerts
GET  /v1/handoffs/dispatch/summary
```

管理后台还包含审计、会话、运营人员、发布、评测、知识、SOP、QA/VOC 和工作台管理接口。这些是治理和消费面，不是客户电商源的直接接入口；完整清单应以运行实例 `/openapi.json` 为准。

## 8. 内部数据库如何承接数据

### 8.1 数据库文件

| 文件 | 用途 | 当前盘点 |
|---|---|---|
| `DATA_DIR/agent.sqlite3` | 业务库、认证、审计、同步、工作台、归一化事实 | 当前约 94 张表；现场需备份并按租户隔离 |
| `DATA_DIR/checkpoints.sqlite3` | LangGraph/Agent 检查点 | 当前为独立 SQLite；不是订单或库存主库 |

业务库中与接入最相关的表族包括：

```text
api_clients                 # 客户端/管理员身份和租户绑定
audit_log                   # 审计
connector_sync_runs         # Connector 同步运行记录
catalog_items               # 商品/SKU 归一化事实
inventory_balances          # 库存事实
commerce_orders             # 订单主事实
commerce_order_lines        # 订单行
commerce_order_events       # 订单事件/历史
commerce_order_logistics    # 物流事实
workspace_conversations     # 工作台会话
workspace_messages          # 工作台消息
```

实际建表会随源码版本演进，现场不要直接按表名写客户 ETL；应通过 Connector 或已定义的内部 API 写入，避免绕过租户、审计、幂等和业务校验。

### 8.2 直接接客户数据库的推荐方式

如果客户选择数据库只读接入：

1. 客户提供专用只读账号，不提供生产写账号。
2. 客户侧建立固定视图，建议覆盖 `catalog`、`inventory`、`orders`、`order_lines`、`fulfillment`、`after_sales`。
3. 一体机侧为客户实现一个 `virtual=false` 的 DB Connector；连接参数进入部署密钥系统，不进入仓库或 Markdown。
4. 查询必须是代码内固定的参数化查询，禁止从 HTTP/聊天请求接收 SQL。
5. 通过 VPN/专线/TLS/CA、连接超时、查询超时、批大小和并发上限保护客户库。
6. 先完成只读 `test_connection`、字段探针、全量同步、增量同步和对账，再考虑外部写回。

当前 `Settings` 没有客户数据库类型、host、port、schema、用户名、密码、TLS/CA 或 DSN 字段；这意味着“现场拿到数据库地址后直接填配置”目前不可行，需要先做客户专用 Connector 和安全配置。

### 8.3 官方 API/ERP 接入方式

如果客户使用平台官方 API、ERP 或 OMS：

- 先取得平台授权范围、店铺 ID、应用/机器人资格、回调地址和限流规则。
- `test_connection` 只做最小授权检查。
- `pull` 将平台字段映射为统一 `PullRecord`，订单必须同时处理订单行；物流和售后另做明确映射。
- Webhook 只负责验签和快速落事件，后续可通过游标拉取完整事实，避免回调缺字段。
- 外部写入初期关闭；如果启用，必须有幂等键、平台请求号和回读验证。

## 9. 现场需要客户提供的资料

### 9.1 先确认接入路线

每个客户、每个店铺先选一种主路线，不要一开始混用：

| 路线 | 需要客户提供 | 适合 |
|---|---|---|
| 官方平台 API | 应用授权、店铺授权、API 权限、回调白名单、限流说明 | 商品、订单、库存、客服 |
| ERP/OMS/WMS API | API 地址、租户/店铺、签名方式、字段字典、分页规则 | 多平台统一订单和库存 |
| 只读数据库 | VPN/专线、只读账号、数据库类型、视图、TLS/CA、稳定更新时间字段 | 订单、库存、商品、财务汇总 |
| 文件交接 | CSV/XLSX 样例、编码、列字典、批次号、传输目录/接口 | 暂无 API 的历史或结算数据 |

### 9.2 最小字段清单

至少拿到一份脱敏样例和字段字典，覆盖：

- 租户、店铺、仓库、平台和渠道稳定 ID。
- 商品 SPU、SKU、条码、标题、规格、上下架、价格、币种。
- 订单 ID、订单状态、支付状态、金额、币种、下单时间、更新时间、订单行。
- 库存 SKU、仓库、在库、预占、可售、在途、更新时间。
- 物流单、承运商、物流状态和最后事件时间；单号按隐私要求脱敏。
- 售后/退款单、类型、状态、申请/更新时间、金额和关联订单。
- 营销消耗、曝光、点击、转化、归因窗口和统计日期。
- 结算、佣金、退款、物流费、税费和对账主键（如果启用财务模块）。

### 9.3 现场必问的边界问题

- 哪个系统是商品、订单、库存、财务各自的权威源？
- `updated_at` 是否稳定、是否有唯一主键并支持增量查询？
- 删除、关闭、退款、拆单、合单、换货如何表达？
- 店铺时区、币种、金额精度和含税口径是什么？
- 客户是否允许保存买家信息？哪些字段必须哈希/脱敏？保留多久？
- 是否只读？若允许写回，哪些动作需要人工确认、回读和撤销？
- 现场网络能否访问源系统？是否需要代理、VPN、白名单或证书？

## 10. 现场联调和验收顺序

### 10.1 不带客户密钥的本机复核

```powershell
$base = "http://127.0.0.1:8092"
Invoke-RestMethod "$base/health"
Invoke-RestMethod "$base/ready"
Invoke-RestMethod "$base/v1/connectors/catalog"
Invoke-RestMethod "$base/v1/connectors/virtual_taobao/test" -Method Post
Invoke-RestMethod "$base/openapi.json" | Out-Null

# 现场演示预置数据：显式确认是虚拟数据；重复执行保持幂等
$preset = Invoke-RestMethod "$base/v1/simulations/virtual-store/load" `
  -Method Post -ContentType "application/json" `
  -Body '{"fixture_id":"qingchuan-home-appliance-v1","confirm_virtual":true}'
$preset.loaded | ConvertTo-Json -Depth 8

# 也可以直接执行仓库内 helper：默认不加载客服会话/LLM
.\deploy\load-onsite-preset.ps1
```

预期：健康/就绪为 200；目录只有 `virtual_taobao`；虚拟测试返回 `mode=virtual`，并明确“不访问淘宝或任何外部系统”。预置接口默认 `include_customer_service=false`，返回 `virtual=true`、`production_claim=false`，并装载 6 个商品、10 条库存、8 个订单以及配套营销/财务/知识演示数据；客服演示数据需要显式把该字段设为 `true`。它只写当前一体机内部 SQLite，不访问客户系统；现场不得把这些数据写成真实经营数据。

### 10.2 真实 Connector 接入顺序

1. 录入租户、店铺、仓库和来源系统映射。
2. `GET /v1/connectors/catalog` 确认目标 Connector 已出现且 `virtual=false`。
3. `POST /v1/connectors/{id}/test` 做无副作用连接测试。
4. 对 `catalog`、`inventory`、`orders` 分别做小批量 Pull，核对字段证据和租户范围。
5. 做一次全量同步，保存批次、耗时、记录数、错误行和 `data_as_of`。
6. 修改源系统一条测试数据，做增量同步，核对游标和高水位线。
7. 重放同一批次，确认幂等；制造同版本不同内容，确认冲突被记录。
8. 检查商品、库存、订单、订单行、物流、售后在内部 API 和页面可见。
9. 检查 Agent 只能读取当前租户/店铺数据，不跨租户、不读取未授权字段。
10. 如需 Webhook，先验签失败用例，再验签成功、重复事件和乱序事件。
11. 如需写回，先 dry-run，再执行，再用平台回读/回执验证；未完成回读前不得宣称成功。
12. 导出现场验收报告和审计记录，记录未接通的模块，不以虚拟数据补齐结论。

### 10.3 最低验收门槛

| 门 | 必须证明 |
|---|---|
| G1 连接 | 真实系统无副作用连接成功 |
| G2 字段 | 商品、库存、订单核心字段逐项对照 |
| G3 全量 | 全量记录数和源系统统计可解释 |
| G4 增量 | 更新一条源数据后能按游标进入内部库 |
| G5 幂等 | 重复批次不产生重复业务事实 |
| G6 冲突 | 同版本不同内容被阻断/记录 |
| G7 删除 | 下架、取消、删除有明确状态语义 |
| G8 恢复 | 断网/超时后可重试，不丢游标 |
| G9 隔离 | 租户、店铺和用户范围不串数据 |
| G10 隐私 | 买家、手机号、地址、物流号按约定脱敏 |
| G11 多用户 | 并发查询不会越权、重复写或破坏游标 |
| G12 写回 | 只有明确授权的动作可执行，并能回读确认 |

## 11. 当前已验证证据和未完成项

本次检查已验证：

- 当前分支和运行实例可读取 OpenAPI 路由。
- `/health`、`/ready` 可用。
- `/v1/connectors/catalog` 当前只有 `virtual_taobao`。
- `POST /v1/connectors/virtual_taobao/test` 返回虚拟模式，并声明不访问外部系统。
- `POST /v1/connectors/customer-db/test` 返回 404，说明当前没有通用客户数据库 Connector。
- `POST /v1/simulations/virtual-store/load` 已新增为现场预置数据入口，要求 `confirm_virtual=true`，默认不依赖客服会话或 LLM，只装载内置脱敏 fixture；定向测试和运行实例验证了首轮创建、第二轮幂等以及商品 6/库存 10/订单 8 的查询结果。
- `GET /v1/readonly-data/readiness?store_id=qingchuan-flagship-001` 能返回只读就绪评估；当前操作范围下真实业务域尚未准备好。
- `agent.sqlite3` 和 `checkpoints.sqlite3` 均存在，内部库与 Agent 检查点库分离。
- LLM 配置已通过独立探针验证；这只证明模型服务可调用，不证明电商源数据已接通。

本次没有声称完成：

- 真实淘宝/天猫 API、ERP、OMS、WMS 或客户数据库连接。
- 真实商品、库存、订单、物流、售后、营销、财务数据拉取。
- 真实淘宝客服消息接收、自动回复或外部写回。
- 客户数据库迁移到 PostgreSQL 等外部数据库。

## 12. 现场交付物清单

离开现场前应带回或归档：

1. 客户源系统和权威域清单。
2. 脱敏字段样例、字段字典和映射表。
3. 授权范围、网络白名单、证书和回调配置的安全记录（密钥本体不进仓库）。
4. Connector `test_connection` 结果。
5. 全量、增量、幂等、冲突、恢复和隔离测试结果。
6. 每个模块的 `ready / attention / missing` 状态。
7. 未接通项、客户待办、下一次联调时间和负责人。
8. 本地 `agent.sqlite3` 备份/恢复验证记录和审计导出。

最终判定口径：只有真实来源、真实授权、真实数据和上述验收证据同时存在，才可写“已接入”；虚拟接口、演示夹具、静态页面和健康检查只能写“可演示”或“内部链路已验证”。
