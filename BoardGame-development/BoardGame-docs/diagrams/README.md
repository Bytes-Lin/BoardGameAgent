# 设计参考图索引

所有 PNG 均为根据已讨论方案重新绘制的静态图，不是运行截图。架构和流程图同时提供 DOT 源文件，UI 图为静态线框。文字需求与规则优先于示例；不把示例身份、目标、倒计时视为特定桌游的正式规则。

| 图示 | 类型 | 文件 |
|---|---|---|
| BoardGame｜模块化单体总体架构 | 流程/架构图（附 DOT 源文件） | [PNG](platform-overview.png) / [DOT](platform-overview.dot) |
| 匿名身份与重连 | 流程/架构图（附 DOT 源文件） | [PNG](identity-flow.png) / [DOT](identity-flow.dot) |
| 房间状态机（服务运行期间） | 流程/架构图（附 DOT 源文件） | [PNG](room-lifecycle.png) / [DOT](room-lifecycle.dot) |
| Room 与 Game Session 的数据边界 | 流程/架构图（附 DOT 源文件） | [PNG](room-session.png) / [DOT](room-session.dot) |
| 单 WebSocket，多业务路由 | 流程/架构图（附 DOT 源文件） | [PNG](ws-routing.png) / [DOT](ws-routing.dot) |
| 聊天频道隔离与授权范围 | 流程/架构图（附 DOT 源文件） | [PNG](chat-access.png) / [DOT](chat-access.dot) |
| 统一行动协议：真人与 AI 共用引擎 | 流程/架构图（附 DOT 源文件） | [PNG](engine-actions.png) / [DOT](engine-actions.dot) |
| Speech Engine｜固定顺序 + 3 分钟自由补充 | 流程/架构图（附 DOT 源文件） | [PNG](speech-flow.png) / [DOT](speech-flow.dot) |
| Voting Engine｜有限两轮阵营协商 | 流程/架构图（附 DOT 源文件） | [PNG](voting-flow.png) / [DOT](voting-flow.dot) |
| AgentScheduler｜三种调度模式 | 流程/架构图（附 DOT 源文件） | [PNG](agent-scheduler.png) / [DOT](agent-scheduler.dot) |
| Agent Runtime｜共享基础设施 | 流程/架构图（附 DOT 源文件） | [PNG](agent-runtime.png) / [DOT](agent-runtime.dot) |
| Game Master｜固定主持 + 可选智能增强 | 流程/架构图（附 DOT 源文件） | [PNG](gm-levels.png) / [DOT](gm-levels.dot) |
| 记忆处理｜原文、摘要与结构化证据 | 流程/架构图（附 DOT 源文件） | [PNG](memory-flow.png) / [DOT](memory-flow.dot) |
| 上下文构建｜预算优先级与按需检索 | 流程/架构图（附 DOT 源文件） | [PNG](context-layers.png) / [DOT](context-layers.dot) |
| Tool 动态加载与二次授权 | 流程/架构图（附 DOT 源文件） | [PNG](tool-resolution.png) / [DOT](tool-resolution.dot) |
| 多桌游复用｜固定适配接口 | 流程/架构图（附 DOT 源文件） | [PNG](game-adapter.png) / [DOT](game-adapter.dot) |
| Game Skills｜按需加载知识 | 流程/架构图（附 DOT 源文件） | [PNG](skill-loading.png) / [DOT](skill-loading.dot) |
| 新桌游导入｜配置优先，验证后注册 | 流程/架构图（附 DOT 源文件） | [PNG](package-import.png) / [DOT](package-import.dot) |
| 开发与生产部署｜单 FastAPI 进程 | 流程/架构图（附 DOT 源文件） | [PNG](deployment-flow.png) / [DOT](deployment-flow.dot) |
| 实施路线｜逐阶段可运行、可测试 | 流程/架构图（附 DOT 源文件） | [PNG](delivery-flow.png) / [DOT](delivery-flow.dot) |
| 游戏大厅与房间列表 | 静态 UI 线框原型 | [PNG](lobby-ui.png) |
| 昵称与头像设置 | 静态 UI 线框原型 | [PNG](profile-ui.png) |
| 房间主布局 · 浅色 | 静态 UI 线框原型 | [PNG](room-light.png) |
| 房间主布局 · 深色 | 静态 UI 线框原型 | [PNG](room-dark.png) |
| 五级人格配置 | 静态 UI 线框原型 | [PNG](personality-ui.png) |
| 历史轮次与投票历史 | 静态 UI 线框原型 | [PNG](history-ui.png) |
| 房主与普通玩家结算按钮 | 静态 UI 线框原型 | [PNG](result-ui.png) |
| 房主转让与转让并退出 | 静态 UI 线框原型 | [PNG](transfer-ui.png) |
| 顺序发言与180秒自由补充 | 静态 UI 线框原型 | [PNG](speech-ui.png) |
| 临时私密聊天与两轮投票弹窗 | 静态 UI 线框原型 | [PNG](faction-ui.png) |
| 公开播报与私密淘汰弹窗 | 静态 UI 线框原型 | [PNG](notification-ui.png) |
