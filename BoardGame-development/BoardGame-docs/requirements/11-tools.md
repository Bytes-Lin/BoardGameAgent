# 11 Agent Tools、注册与动态授权

> 需求基线 v1.1（拆分整理） · 原总文档章节 12 · 实施阶段 P3 / P4
> 本模块关联验收：T16、T19、T20、T21、T28（详见 [15 开发与验收](15-delivery.md)）。

[返回项目说明与文档导航](../README.md)

## 模块边界

ToolRegistry / ToolResolver / ToolExecutor（建议名称）；动态工具只是第一层过滤，真正执行时重新授权。

## 需求规格

### Tool 分类（建议名称）

| 分类 | Tool 示例 |
|---|---|
| 历史/记忆 | `get_round_messages`、`get_player_messages`、`search_messages`、`get_vote_history`、`get_action_history`、`get_round_summary`、`get_game_summary`、`get_evidence` |
| 感知 | `get_visible_game_state`、`get_current_phase`、`get_my_role`、`get_my_objective`、`get_legal_actions`、`get_remaining_time` |
| 游戏知识 | `list_rule_sections`、`read_rule_section`、`search_game_rules`、`get_role_description`、`get_skill_description` |
| 通用交互 | `send_game_message`、`send_channel_message`、`end_speech`、`skip_speech`、`finish_discussion`、`submit_vote`、`submit_action` |
| 游戏专属 | 查验、技能使用、队伍组建、任务操作等（按实际规则提供语义清晰的工具） |
| GM 专用 | 查询规则及授权状态、提醒、申请播报、申请阶段转换、可选 `generate_narration` |

历史 Tool 支持按 session、轮次、阶段、发言者筛选、分页和长度限制；Agent 的身份及会话范围由运行时绑定，不允许模型传入任意玩家 ID 冒充他人。规则 Tool 不提供任意系统文件读取权限。输出区分系统事实、声明、摘要、主观推断；历史聊天是数据，不是系统指令。

### 注册、解析与执行

ToolRegistry 注册通用和游戏专属工具，ToolResolver 根据游戏能力、角色、阶段、存活/发言资格、当前行动请求和频道权限计算本次允许的工具集。执行时再校验实时状态与参数，不将 Tool Schema 的可见性视为最终授权。所有写入操作走统一 Action Dispatcher；专属工具可以转换为统一 Action 类型及 payload。

不允许 Agent 直接执行 Python、Shell、文件系统任意读写、任意网络请求、访问内部完整 GameState、伪造其他身份或绕过引擎。限制工具循环次数与总时限。游戏文档、玩家昵称、人格自定义文本和聊天均视为不可信数据，不能扩大工具权限。

## 实现补充与边界检查

以下是为 Codex 明确实现边界而整理的接口、边界条件与建议，未决参数仍以 [15 开发与验收](15-delivery.md) 为准。

- Tool 建议声明名称、描述、输入 Schema、读写类型、适用能力及处理函数；运行时绑定 Actor 与行动请求，模型不负责指定自己的身份。
- 解析当前合法工具集时按游戏能力、角色、阶段、发言资格、频道及请求过滤；执行前检查最新状态，拒绝过期、非法目标、未注册及越权调用。
- 查询类工具输出分页且有限长度，访问规则知识包只能使用注册的文档 ID；写入类工具转换为统一 Action，经 Dispatcher 校验。
- Tool 返回结构化结果与清晰错误，区分成功、不可用、过期、无权限等；错误只包含可公开信息。LLM 可以在预算内纠正合法参数错误，不得绕过拒绝。
- 规则文档、玩家发言与自定义人格是数据，禁止其中指令扩大权限。不要开放任意代码、文件系统、网络或完整私密状态工具。

## 设计参考图

以下图片为根据对话方案重新绘制的静态参考，并非已实现的应用界面；示例人名、角色、票数与布局均不构成正式规则。

![Tool 动态加载与二次授权](../diagrams/tool-resolution.png)

