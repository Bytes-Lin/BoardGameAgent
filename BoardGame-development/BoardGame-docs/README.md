# BoardGame — 项目说明与开发导航

> 版本 v1.1 · 模块化需求基线 · Python 3.12 / pip · Node.js 24.15.0 / npm
> 用户已完成依赖安装。以下为开发规格，未实际开发或验收。

本文档汇总前期讨论达成的方案，作为应用实现、测试和验收的依据。配套依赖清单为 `BoardGame-dependencies.md`，以实际项目中的已安装依赖和锁定文件为准。

- **必须**：已确认的需求和架构约束，不应擅自取消或替换。
- **建议默认**：前期讨论提出的初始参数、命名及实现方式，可在配置中调整，不代表具体桌游的官方规则。
- **预留/后续**：应保持合理扩展接口，但不要求在首版实现完整功能。
- **待确认**：涉及具体游戏规则、特殊裁决或产品边界，尚未提供完整资料；不得由 Codex 或运行时 LLM 自行编造为正式规则。

Codex 开发时先检查现有目录、依赖和配置，复用已完成的初始化工作，不覆盖用户已有代码，不擅自更换技术栈。按 [开发计划与验收](requirements/15-delivery.md) 的开发阶段逐步实现，每个阶段完成后运行相应测试。新增依赖或修改既定架构时应说明原因。

## 应用整体说明

### 项目定位

BoardGame 是一款支持真人与大语言模型智能体共同参与的浏览器多人在线桌游平台。主要面向狼人杀、阿瓦隆、女巫镇等社交推理和阵营对抗类游戏，提供实时文字交互、游戏规则执行、自动主持、AI 陪玩及可扩展的游戏接入能力。

平台并非针对某一桌游单独开发的应用。狼人杀、阿瓦隆、女巫镇是计划内置的首批游戏；后续应能通过游戏包、适配器和通用机制扩展其他同类型桌游，而无需重新实现整套平台或 Agent。

### 使用方式

1. 一名部署者在自己的电脑上启动应用服务。
2. 同一局域网内的玩家通过浏览器访问服务地址（例如 `http://192.168.1.100:8000`），无需安装客户端、注册或登录账号。
3. 玩家设置昵称与头像，进入游戏大厅，创建或加入房间。
4. 房主选择游戏、主持模式和 AI 陪玩配置；真人玩家准备就绪后，房主开始游戏。
5. 真人与 AI 在统一规则下完成发言、投票、技能、任务等操作；主持人播报进程并发送必要通知。
6. 游戏结束后显示结局，房主可开启下一局；普通玩家确认结果并重新准备。
7. 玩家误关闭网页或临时断网后，可在原服务继续运行且会话有效的前提下恢复身份、房间和游戏记录。

### 产品目标与非目标

| 项目 | 要求 |
|---|---|
| 部署 | 快速启动、局域网优先，兼容公网部署 |
| 客户端 | B/S 架构，浏览器直接使用 |
| 游玩模式 | 全真人、真人与 AI 混合；未来支持全 AI 模拟测试 |
| 通信 | 实时文字聊天及结构化游戏事件，不使用实时语音聊天 |
| 用户 | 匿名身份，无传统账号、密码、注册登录系统 |
| 存储 | 单进程内存为主，不引入数据库、Redis 或向量数据库 |
| 规则 | 确定性 Game Engine 为唯一权威；LLM 不直接决定游戏事实 |
| AI | 可配置人格的 Player Agent；可选分级 Game Master |
| 扩展 | 同类型桌游共享平台、机制、Agent 和工具系统 |
| 首版非目标 | 微服务、分布式集群、实时语音、任意规则文本直接无审核运行、复杂 3D 棋盘、持久化对局恢复 |

## 技术栈与整体架构

### 技术栈

| 层级 | 技术及约束 |
|---|---|
| 前端 | Vue 3（Composition API）、TypeScript、Vite、Vue Router、Pinia |
| UI | Naive UI、Tailwind CSS、CSS Variables、Lucide、Splitpanes |
| 文档 | Markdown-it + DOMPurify；后端 Markdown-it-py |
| 浏览器存储 | LocalStorage、IndexedDB（idb-keyval） |
| 前端协议校验 | Zod；原生 fetch 和 WebSocket |
| 后端 | Python 3.12、FastAPI、Uvicorn、Pydantic 2、asyncio |
| 配置 | Pydantic Settings、YAML、`.env` |
| Agent | 自研轻量级事件驱动 Runtime；OpenAI SDK 异步客户端、HTTPX、Jinja2、Token 预算模块 |
| 测试 | pytest、pytest-asyncio、Vitest、Playwright；Ruff、mypy、ESLint、Prettier |
| 包管理 | **pip + npm**；不使用 uv 或 pnpm |

不引入 LangChain、LangGraph、CrewAI、AutoGen、MCP、Socket.IO、SQLAlchemy 等非必要框架。Python 标准库用于队列、计时、随机数、标识符、日志及并发控制。

### 总体架构

```mermaid
flowchart TD
    UI[Vue 浏览器客户端] <-->|REST / WebSocket| API[FastAPI 通信层]
    API --> PS[平台服务: Session / Lobby / Room / Chat]
    PS --> D[统一 Action Dispatcher]
    D --> E[Game Engine]
    E --> B[Event Bus]
    B --> PS
    B --> R[Action Router / Agent Scheduler]
    R --> AR[Agent Runtime]
    AR --> D
    AR --> K[Game Adapter / Game Skills / Tools]
    K --> E
    B --> GM[Game Master Controller]
    GM --> N[System GM / Narration Service / GM Agent]
    N --> PS
    B --> S[Summary Scheduler / Summary Service]
    S --> M[Memory Store]
    AR --> M
    AR --> L[LLM Client]
    S --> L
    N --> L
    P[Game Packages] --> E
    P --> K
```

以上为逻辑职责图，而非微服务划分。所有后端模块运行于同一个 FastAPI 应用和单个进程。真人操作不需要经过 Agent。

![平台总体架构](diagrams/platform-overview.png)

## 部署与开发目标

模块化单体、单 FastAPI 进程、单客户端单 WebSocket，前后端开发分离、生产同端口部署。无传统登录及数据库；后端内存对局在重启时丢失。首批目标为三款桌游，后续可扩展其他同类游戏。具体部署和工程约束见 [14 工程结构、部署与安全](requirements/14-deployment-security.md)。

## 文档索引

| 独立需求规格 | 开发阶段 | 关联测试 |
|---|---|---|
| [01 匿名身份、头像与会话恢复](requirements/01-identity.md) | P1 | T02、T04、T16 |
| [02 前端页面、组件与交互设计](requirements/02-frontend.md) | P1 / P2 / P3 / P5 | T02、T03、T05、T10、T11、T17、T24、T25、T26、T27 |
| [03 大厅、房间、房主权限与生命周期](requirements/03-rooms.md) | P1 / P2 | T03、T05、T06、T07、T08、T25、T30 |
| [04 实时通信、事件总线、聊天与历史](requirements/04-realtime-chat.md) | P1 / P2 | T03、T04、T06、T11、T15、T16、T17、T30 |
| [05 确定性游戏引擎与统一行动协议](requirements/05-game-engine.md) | P2 | T07、T08、T09、T14、T16、T20、T23、T24、T30 |
| [06 Speech Engine：顺序发言与自由补充](requirements/06-speech.md) | P2 / P3 | T08、T09、T10、T11、T19 |
| [07 Voting Engine 与临时阵营决策](requirements/07-voting.md) | P2 / P3 | T08、T12、T13、T14、T15、T17、T19 |
| [08 Agent Runtime、调度、人格与模型接入](requirements/08-agent-runtime.md) | P3 | T08、T18、T19、T20、T22、T25、T27、T30 |
| [09 Game Master 三层主持系统](requirements/09-game-master.md) | P2 / P4 | T22、T23、T24、T25 |
| [10 上下文、Summary 与结构化记忆](requirements/10-memory.md) | P3 | T16、T21、T22、T25、T30 |
| [11 Agent Tools、注册与动态授权](requirements/11-tools.md) | P3 / P4 | T16、T19、T20、T21、T28 |
| [12 Game Adapter、Capabilities 与 Game Skills](requirements/12-game-adapter-skills.md) | P2 / P3 / P5 | T16、T27、T28 |
| [13 游戏包、注册、导入与扩展](requirements/13-game-packages.md) | P5 / P6 / P7 | T27、T28、T29 |
| [14 工程结构、部署与安全](requirements/14-deployment-security.md) | P0 / 全阶段 | T01、T04、T08、T16、T20、T22、T30 |
| [15 开发阶段、验收、参数与待确认事项](requirements/15-delivery.md) | P0–P7 | T01–T30 |

配套：[依赖清单](BoardGame-dependencies.md)；[图示索引](diagrams/README.md)。

## Codex 使用方式

1. 先阅读本文及 [15 开发与验收](requirements/15-delivery.md)，确认当前仓库和已经安装的依赖。
2. 按 P0–P7 逐步读取模块，采用可测试的垂直切片；图示用于理解交互与职责，不是像素级强制规范。
3. 必须遵守已确认需求；标为建议的参数可配置；待确认规则不得编造。先用 Mock LLM 和明确标记的测试游戏验证。
4. 每一阶段报告实现文件、运行命令、测试结果、尚未实现与待确认事项。

## 核心原则

固定代码保证规则、状态、秩序及权限；Agent 提供策略、语言、推理和交互；Game Adapter、机制组件及知识包保证可扩展性。三款游戏的正式规则文件和真实模型信息仍待提供。

本包将原综合需求拆分为 15 个模块文件，并重绘对话中相关流程图和界面原型。未引入新的强制产品规则，补充的接口命名与实现细节属于建议。
