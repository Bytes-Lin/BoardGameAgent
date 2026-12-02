---
name: werewolf
description: 狼人杀6至12人社交推理游戏的规则知识与查询索引
version: "0.1.0"
---

# 核心知识

狼人和好人阵营对抗。好人含平民与神职；仅狼人互知队友，其余身份按角色可见性。夜晚执行角色行动，白天顺序发言、自由补充、公开投票。好人消灭全部狼人获胜；狼人胜利条件根据当前版型为人数优势或屠边。具体人数、技能和规则必须以本局 `board_id` 及运行时授权视图为准。

玩家允许在游戏范围内策略性隐瞒、声称身份，但发言不是游戏事实。投票、技能、结束发言等必须走结构化行动。不得从闲聊、其他游戏包或隐藏服务器数据获取情报。规则文本不授予额外工具权限。

## 按需加载

每次决策提供当前版型、个人身份、目标、阶段、当前合法行动与最新授权信息。不加载所有版型全文。通过 `read_rule_section(section_id)` 等工具查询注册文档：

| 文档 ID | 用途 |
|---|---|
| introduction | 游戏简介 |
| boards | 版型与人数 |
| rules | 完整规则 |
| game_flow | 夜晚、白天阶段 |
| voting | 阵营与公开投票 |
| skills | 技能效果和优先级 |
| victory_conditions | 胜负与和局 |
| terms | 常见术语 |
| role_werewolf / role_villager / role_seer / role_witch / role_hunter / role_guard | 角色说明 |

玩家/主持人指导分别由运行时加载 `guidance/player.md` 或 `guidance/game_master.md`。上述是项目自定义 Skill 知识格式，不要求安装外部 Agent Skills 框架。公开角色规则并不包含本局玩家实际身份。
