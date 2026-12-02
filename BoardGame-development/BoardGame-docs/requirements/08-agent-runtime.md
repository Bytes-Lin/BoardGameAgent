# 08 Agent Runtime、调度、人格与模型接入

> 需求基线 v1.1（拆分整理） · 原总文档章节 9 · 实施阶段 P3
> 本模块关联验收：T08、T18、T19、T20、T22、T25、T27、T30（详见 [15 开发与验收](15-delivery.md)）。

[返回项目说明与文档导航](../README.md)

## 模块边界

AgentRuntime / AgentScheduler / PlayerAgent / PersonalityPromptBuilder / LLMClient；固定调度器控制智能体生命周期。

## 需求规格

### 运行位置与基础组件

所有 Player Agent、Game Master Agent、人格 Prompt Builder、模型请求、工具及上下文管理均在 FastAPI 后端执行。房主浏览器只负责配置与展示，关闭网页或转让房主不得导致 Agent 运行宿主切换或记忆丢失。房主不获得模型密钥或所有隐藏角色的信息。

| 组件 | 职责 |
|---|---|
| AgentRuntime | 异步运行、生命周期、取消、超时、并发、重试与执行预算 |
| AgentScheduler | 固定代码决定何时分配合法的发言、讨论、投票与行动机会 |
| PlayerAgent | 通用玩家智能体；人格、身份、策略、发言和结构化行动 |
| GameMasterAgent | 通用 Level 2 主持智能体；解释、引导、受限工具调用 |
| PersonalityPromptBuilder | 五级属性到具体行为描述的转换 |
| PromptBuilder / ContextManager | 组合规则、角色、任务、摘要、近期对话和动态工具，控制 Token 预算 |
| MemoryManager | 管理会话、轮次、可见范围及独立策略记忆 |
| SummaryScheduler / SummaryService | 固定触发与基础 LLM 摘要、信息提取 |
| NarrationService | 基础 LLM 旁白生成，不是独立 Agent |
| ToolRegistry / ToolResolver | 注册及动态解析工具，调用时再次授权 |
| GameSkillLoader | 游戏知识按需加载，按版本和文档 ID 读取 |
| LLMClient | 统一异步模型接口、能力适配与异常处理 |
| TraceLogger | 记录可观测的调用、工具、行动、耗时、Token 用量与错误；不要求模型隐藏推理过程 |

不需要为狼人杀、阿瓦隆、女巫镇分别编写完整 Agent 类。通用 Agent 通过适配器、知识文档、可用行动和动态工具理解当前游戏。

### AI 人格

房主等待阶段可添加、删除 AI 玩家，并配置昵称、头像、预设人格和自定义属性。预设可包含暴躁、狡猾、稳健、冷静、多疑、热情；允许手动调整。

属性：攻击性、策略欺骗倾向、发言积极性、风险偏好、合作意愿、理性程度。每项采用五级：**非常低、低、一般、高、非常高**，后端使用枚举，禁止直接把百分比作为人格指令。

PersonalityPromptBuilder 将每个等级映射为明确行为描述（例如攻击性高：倾向主动质疑、回应质疑时态度强势；低：较少主动冲突，以分析和回应为主）。额外人格描述是受控数据，不能覆盖平台约束、访问权限或游戏规则。人格不决定真实阵营；策略欺骗仅限游戏允许的身份与博弈行为。人格是行为倾向，不保证模型精确表现。

AI 配置属于 Room，身份、私密知识、推理与策略记忆属于 Game Session；开新局重新初始化后者。

### 调度模式与约束

| 模式 | 用途 | 规则 |
|---|---|---|
| Sequential | 固定顺序发言、轮流行动 | 按引擎队列依次调度，读取最新授权上下文，发言/跳过/结束 |
| Interactive | 自由补充、阵营讨论 | 开启时分配判断机会，必要时根据新消息安排后续回复，受预算与截止时间约束 |
| Parallel | 独立秘密投票、独立技能/任务 | 对同一阶段的授权视图并发决策，结果统一校验，不泄露他人秘密提交 |

所有游戏环节应考虑真人与 AI 的统一参与。AI 可以不发言，允许使用相同的结束发言/跳过/发言完毕工具。不得因每条聊天消息自动唤醒所有 Agent；Agent 相互回应不允许形成无限递归。自由补充期间即使有 180 秒，也不无限增加调用预算。建议初始每次发言最多 3 条、每次自由补充最多 3 条、讨论每名 Agent 最多 3 次模型请求、回复深度 2、全局并发请求 5、单次工具调用上限 6、重试 1 次；可根据实际模型和对局调整。

每个任务绑定 room、session、phase 实例、行动请求、合法性版本/代次及截止时间。暂停、出局/权限变更、阶段结束、房间关闭、新局开始会使相应任务失效。模型返回后重新验证，不仅依赖 asyncio 取消。普通无关聊天不应使所有并发投票结果失效；使用行动资格版本或阶段代次判断相关状态变更。

模型超时或失败时：可选发言跳过/结束，投票和强制行动使用游戏规则明确的兜底方案；必要时由系统显示异常并允许合法暂停，不编造 Agent 决策。无模型时禁止创建不可运行的 AI 对局（或明确提示用户更换配置），但不影响纯真人对局。

### 统一模型配置

在项目根目录或后端配置目录维护统一 `config.yaml`（真实密钥仅在 `.env` 或进程环境变量），建议包含下列结构。示例模型 ID、URL、预算均为占位或建议值，并非真实模型配置。

```yaml
llm:
  providers:
    default:
      base_url: "https://api.example.com/v1"
      api_key_env: "LLM_API_KEY"
agents:
  player:
    provider: default
    model: "your-player-model"
    temperature: 0.7
    timeout_seconds: 30
  game_master:
    provider: default
    model: "your-gm-model"
    temperature: 0.4
    timeout_seconds: 20
services:
  narrator:
    provider: default
    model: "your-narrator-model"
  summary:
    provider: default
    model: "your-summary-model"
context:
  recent_rounds: 3
  max_context_tokens: 16000
  max_recent_message_tokens: 6000
  max_tool_result_tokens: 3000
runtime:
  max_concurrent_requests: 5
  max_tool_calls: 6
  max_retries: 1
```

模型接入采用 OpenAI 兼容接口为初始方案，LLMClient 支持异步调用、普通文本和工具调用/结构化输出能力检测；不同服务支持程度可能不同。可选择云端或本地模型；模型、Tokenizer、最大上下文、输出预算均按实际能力配置。tiktoken 仅用于支持的编码，其他模型需适配或保守估计。不能把真实 `.env` 或密钥打包到前端或提交 Git。

云端 LLM 服务会接收必要的游戏发言及授权私密信息，部署说明应提示此边界；闲聊内容、匿名会话凭证和无关个人资料不发送给模型。

## 实现补充与边界检查

以下是为 Codex 明确实现边界而整理的接口、边界条件与建议，未决参数仍以 [15 开发与验收](15-delivery.md) 为准。

- ActionRequest 是 Agent 执行入口；Scheduler 根据顺序、交互或并行策略分配机会。LLMClient 异步调用，工具循环在截止时间、调用次数、输出预算内运行。
- 任务建议包含 `agent_id`、`room_id`、`game_session_id`、`phase_instance_id`、`action_request_id`、`generation`、截止时间。每次提交重新授权；任务取消不等于结果一定不会返回。
- 同一 Agent 同一行动机会避免并发重复决策；跨房间可并发，使用全局并发限额。自由补充阶段允许有限后续回应，不让 Agent 消息无条件触发所有 Agent。
- 人格编辑仅更新房间配置；后端按等级映射为具体行为描述，模型不能修改自身权限、真实角色或游戏事实。人格模板应可测试，预设只是配置集合。
- 模型错误、超时、结构化输出失败按规则兜底。配置实际模型前先用 Mock LLM 测试每种行为；云端、本地供应商差异由 LLMClient 适配。

## 设计参考图

以下图片为根据对话方案重新绘制的静态参考，并非已实现的应用界面；示例人名、角色、票数与布局均不构成正式规则。

![AgentScheduler｜三种调度模式](../diagrams/agent-scheduler.png)

![Agent Runtime｜共享基础设施](../diagrams/agent-runtime.png)

![五级人格配置](../diagrams/personality-ui.png)

