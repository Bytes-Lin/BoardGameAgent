# 12 Game Adapter、Capabilities 与 Game Skills

> 需求基线 v1.1（拆分整理） · 原总文档章节 13.1–13.2 · 实施阶段 P2 / P3 / P5
> 本模块关联验收：T16、T27、T28（详见 [15 开发与验收](15-delivery.md)）。

[返回项目说明与文档导航](../README.md)

## 模块边界

固定 Python Adapter 接口 + 游戏能力声明 + 渐进加载 Markdown；不是独立 Agent 或模型生成的接口。

## 需求规格

### 游戏适配器是固定程序接口

Game Adapter 是确定的 Python Protocol/接口，不是 Agent Tool。每款游戏或共享适配器实现该接口；Tool 内部调用它。建议职责如下（签名与类型在实现时统一完善）：

```python
class GameAdapter(Protocol):
    def get_public_view(self, state): ...
    def get_player_view(self, state, player_id): ...
    def get_legal_actions(self, state, player_id): ...
    def get_player_objectives(self, state, player_id): ...
    def get_available_tools(self, state, player_id): ...
    def get_rule_sections(self): ...
    def format_public_event(self, event): ...
    def get_round_summary_data(self, state, round_id): ...
```

接口必须类型化、可测试、可版本化。适配器只返回经过授权的数据。平台根据 Game Capabilities 动态启用 UI、机制、Agent Tool，例如 hidden_roles、factions、voting、elimination、day_night、temporary_channels、team_selection、missions、role_skills。具体合法性还要由规则判断。

阿瓦隆类游戏与狼人杀类游戏可以共用聊天、身份、投票、主持和 Agent，但不能把淘汰、夜晚、技能规则强加给所有游戏。女巫镇的具体规则版本与玩法须由用户提供资料后落实。

### Game Skills：Markdown 知识的渐进式加载

每款游戏的说明书、简介、规则、玩法、流程、角色、技能和胜利条件整理成 Markdown 文档，供真人玩家在前端阅读，也供模型通过受控 Tool 查询。借鉴 Agent Skills 的渐进式披露思想，而非依赖外部 Skills 框架。

加载顺序：仅选择当前游戏及版本 → 读取 `SKILL.md` 的元数据和核心索引 → 注入核心规则、当前角色和目标 → 需要时通过 Tool 读取指定章节或角色/技能说明 → 动态提供当前合法行动工具。其他游戏规则不进入当前 Agent 上下文。

GameSkillLoader 通过注册的文档 ID 和权限读取文件，禁止任意路径、目录穿越、访问密钥或其他游戏私密资料。规则文档和执行定义版本绑定，禁止导入的文本指令覆盖平台安全约束。

## 实现补充与边界检查

以下是为 Codex 明确实现边界而整理的接口、边界条件与建议，未决参数仍以 [15 开发与验收](15-delivery.md) 为准。

- Adapter 向平台提供规则版本、授权状态视图、合法动作、角色目标、可用工具、事件格式和摘要数据。Agent Tool 调用 Adapter，不直接获取完整引擎状态。
- Game Capabilities 用于选择通用 UI 和候选机制，例如淘汰、任务、队伍组建；真实权限仍由阶段及角色规则判定。不得把淘汰字段或昼夜流程硬编码进所有桌游。
- 当前房间锁定游戏 ID 及规则版本；SkillLoader 只索引这一游戏的 Markdown 文件，先加载核心指导，随后按章节/文档 ID 读取所需细节。
- 同一套公开规则文件供真人阅读和 Agent 查询。文档与可执行规则绑定版本；私人局内信息不写入公开知识文档。
- 第一批内置游戏仅为狼人杀、阿瓦隆、女巫镇的目标范围；具体规则待提供。增加新游戏不得要求重写通用 Agent。

## 设计参考图

以下图片为根据对话方案重新绘制的静态参考，并非已实现的应用界面；示例人名、角色、票数与布局均不构成正式规则。

![多桌游复用｜固定适配接口](../diagrams/game-adapter.png)

![Game Skills｜按需加载知识](../diagrams/skill-loading.png)

