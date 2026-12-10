# LangGraph Agent 设计

## 1. 当前范围

推荐主链路由 `backend/mainapp/services/agent_graph.py` 中的 LangGraph
`StateGraph` 编排。图负责意图、上下文、食谱/餐馆分支、汇合、解释和最终
`RecommendationResult` 组装；`recommendation.py` 仍负责幂等预检、图调用和事务落库。

当前不是“多个 LLM 自由对话”。节点以确定性服务和 Provider 为主，LLM 只允许参与后续的
意图改写和解释生成。健康硬约束与 POI 事实仍由规则、数据库和 Provider 决定。

## 2. 图结构

```mermaid
flowchart LR
    START --> supervisor
    supervisor --> context
    context -->|recipe| recipe_agent
    context -->|restaurant| restaurant_agent
    context -->|both| recipe_agent
    context -->|both| restaurant_agent
    context -->|no result branch| join
    recipe_agent --> join
    restaurant_agent --> join
    join --> restaurant_finalize
    restaurant_finalize --> merge
    merge --> explain
    explain --> finalize
    finalize --> END
```

节点职责：

| 节点 | 职责 |
|---|---|
| `supervisor` | 调用确定性意图路由，生成 `recipe / restaurant / both` 执行计划 |
| `context` | 加载画像、健康约束和位置，确定半径 |
| `recipe_agent` | 食谱召回、硬约束前置过滤、独立评分与 MMR |
| `restaurant_agent` | 并行获取地图 POI，Provider 最多尝试 2 次 |
| `join` | 等待已启动的食谱/餐馆分支结束 |
| `restaurant_finalize` | POI 落库、餐馆评分、内容链接聚合 |
| `merge` | 稳定合并 trace 和 timings |
| `explain` | 生成决策摘要与解释轨迹 |
| `finalize` | 组装完整 `RecommendationResult` |

## 3. 并行与 SQLite 约束

`both` 场景由条件边一次返回两个目标节点，LangGraph 在同一并行步骤调度
`recipe_agent` 与 `restaurant_agent`。

餐馆分支只执行网络 POI 获取；SQLite 写入、查询、排序和内容聚合放在汇合后的
`restaurant_finalize`。这是为了避开 SQLite 共享缓存下的表级锁，避免把数据库并发问题
伪装成 Agent 失败。迁移到 PostgreSQL 后可以把更多数据库工作移回分支内，但当前不这样做。

单元测试的 `TestCase` 会在主线程事务中准备数据。`mainapp/apps.py` 仅在 Django 共享内存
测试库上启用 `read_uncommitted`，使 LangGraph 工作线程能读取测试数据；该设置不会作用于
本地文件数据库或正式数据库。

## 4. 失败与降级

- 地图 Provider 失败：节点内重试 2 次；仍失败时使用本地种子餐馆，写入
  `degraded_reasons`，主请求保持 200。
- 内容 Provider 失败：只写 `partial_errors`，不影响餐馆结果。
- Embedding Provider 失败：食谱检索内部退回关键词分。
- 健康硬约束：始终在打分前由确定性规则过滤，LLM 无权覆盖。
- POI 名称、地址、营业状态：只来自地图 Provider 或种子数据。
- 节点预算：`RECOMMENDATION_NODE_BUDGETS` 配置 `recipe_agent`（默认 6 秒）、
  `restaurant_agent`（默认 8 秒）、`content`（默认 5 秒）。超预算节点在 trace 中标记
  `status=error`，并按分支降级：

| 节点 | 超时后的行为 | 结果标记 |
|---|---|---|
| `recipe_agent` | 跳过食谱检索，餐馆分支继续 | `partial_errors` 写 `NODE_TIMEOUT`（provider=recipe） |
| `restaurant_agent` | 跳过 POI 拉取，回退种子餐馆 | `degraded=true`，`degraded_reasons.code=NODE_TIMEOUT`，`map_state.reason=provider_timeout` |
| `content` | 停止后续探店链接聚合，保留已排序餐馆 | `partial_errors` 写 `NODE_TIMEOUT`（provider=content） |

预算使用协作式检查：在每次昂贵调用前判断剩余时间，餐馆 Provider 的单次超时取
“剩余预算 / 2”，因此两次重试共享同一份节点预算。`context` 只做本地数据库读取，
本轮不设放弃式超时，避免被放弃的线程继续写 SQLite。

## 5. 轨迹与 SSE

合并后的 `trace.agent` 顺序固定为：

```text
supervisor
intent
profile
health_constraint
location
recipe_retrieval          # 按意图出现
restaurant_retrieval      # 按意图出现
ranking
explanation
```

`/chat/stream` 由 `iter_graph_events()` 驱动，使用 LangGraph
`stream_mode=["debug", "values"]`：

- `debug` 的 `task` 事件在节点进入时转为 `agent_status(running)`。
- `debug` 的 `task_result` 携带节点真实产出，转为 `agent_status(done)`，`duration_ms`
  来自节点内部计时，而不是事后估算。
- `values` 的最后一个块是合并后的完整状态，用于落库和 `result` 事件。
- 当前意图下未调度的分支在 supervisor 完成后补发 `agent_status(skipped)`。

对外事件顺序仍为 `session -> agent_status* -> intent -> token* -> result -> done`。
`session` 在预检完成后立即发送；双分支场景中两条 `running` 可以并发出现，但
`result.trace` 仍按稳定顺序返回。

会话行在图执行成功后才落库（`completed` / `partial`），图内未预期异常时落库
`failed` 并发送 `error -> done(failed)`，不会返回 HTTP 500。

## 6. 验证

后端图编排测试覆盖：

- `both` 的两个分支在同一并行步骤启动。
- 双场景最终 trace 顺序稳定。
- 地图 Provider 失败时重试 2 次并回退种子餐馆。
- `agent_status(running)` 在图执行结束前推送（阻塞解释节点验证）。
- 图内未预期异常发送 `error -> done(failed)` 并落库 `failed` 会话。
- 非活动分支收到 `skipped`，幂等重试走回放而不重新执行图。
- 食谱、餐馆、内容三类节点超时分别走对应降级，仍返回 200 且 `done.status=partial`。
- 原有食谱、餐馆、硬约束、历史快照、反馈幂等与 SSE 契约回归。

## 7. 后续工作

- 为节点增加强制取消（当前只有协作式预算检查，无法中断已经阻塞的调用）。
- 增加 Supervisor 动态计划和可审计的节点决策理由。
- 在 M6 中比较 LangGraph 多 Agent 与固定顺序单 Agent 的质量、延迟和成本。
