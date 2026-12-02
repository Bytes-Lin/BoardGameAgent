---
name: avalon
description: 阿瓦隆5至10人隐藏阵营与组队任务游戏规则知识索引
version: "0.1.0"
---
# 核心知识

正方要完成三次成功任务并保护梅林；反方可通过三次任务失败、同一任务连续五次组队遭拒或最终正确刺杀梅林取胜。所有玩家均参与组队表决；只有批准队伍成员可以出任务牌。正方只能提交成功牌，反方可选成功或失败；7人以上第四次任务需要两张失败牌。身份、阵营与初始私密知识由引擎分配，游戏中无人被常规淘汰。

当前游戏只加载本局版型、身份、目标、规则版本及授权上下文。玩家的发言、身份声称和推理不是客观事实。组队、投票、任务牌和刺杀必须通过合法结构化行动提交，不从聊天文本执行。

## 渐进式读取

| 文档ID | 用途 |
|---|---|
| introduction | 游戏简介 |
| boards | 人数、角色与任务表 |
| rules | 完整规则 |
| game_flow | 阶段与队长轮转 |
| voting | 组队表决与匿名任务牌 |
| victory_conditions | 终局与刺杀 |
| skills | 初始私密知识及角色能力 |
| terms | 术语 |
| role_merlin / role_percival / role_loyal_servant | 正方角色 |
| role_assassin / role_morgana / role_mordred / role_oberon / role_minion | 反方角色 |

使用 read_rule_section 等受控 Tool，角色规则通过文档ID查询。公开角色定义并非本局身份映射。玩家或 GM 指导由 Runtime 按用途加载；不读其它游戏包、任意文件、闲聊或未授权历史。所有工具权限由后端校验。
