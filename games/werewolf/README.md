# 狼人杀｜BoardGame 第一款内置游戏规则包

版本：0.1.0 · 开发规格（待用户确认并经实现、测试后发布）

本包是此前 BoardGame 项目需求基线 v1.1 的第一款具体游戏扩展。使用 Markdown 知识、YAML 规则定义、固定代码适配器契约及验收场景，不含实际 Python/Vue 实现，也不声称直接导入即可运行。所有规则均指本平台首版，不宣称为唯一官方规则。

## 给 Codex 的入口

1. 先阅读项目 `BoardGame-docs/README.md` 与 `requirements/05-game-engine.md`、`06-speech.md`、`07-voting.md`、`08-agent-runtime.md`、`09-game-master.md`、`10-memory.md`、`11-tools.md`、`12-game-adapter-skills.md`、`13-game-packages.md`。
2. 阅读本包 `manifest.yaml`、`definition.yaml`、[引擎实现契约](implementation/engine-contract.md) 及 [规则正文](skills/references/rules.md)。把 YAML 字段映射至既有固定接口，不为此另起一套 Agent 或直接执行 YAML 表达式。
3. 实现、注册 WerewolfAdapter 与规则处理器，复用通用 Speech/Voting/Action/Timer/Room/Agent 模块；不编写狼人杀专属 Agent Runtime。
4. 在房间设置选择 6–12 人版型，真人与 AI 共同占座，上帝不占玩家席位。按所选板子确定角色数量及规则；开局后锁定配置。
5. 按 `tests/scenarios.yaml` 实现 pytest 与多客户端端到端测试，先验证全真人与系统主持，再验证 AI 陪玩、AI 旁白和 GM Agent。

## 阅读导航

- [游戏简介](skills/references/introduction.md)、[版型与人数](skills/references/boards.md)、[完整规则](skills/references/rules.md)
- [游戏流程](skills/references/game_flow.md)、[投票规则](skills/references/voting.md)、[技能结算](skills/references/skills.md)、[胜负规则](skills/references/victory_conditions.md)、[术语](skills/references/terms.md)
- [Game Skill 入口](skills/SKILL.md)、[玩家指导](skills/guidance/player.md)、[主持人指导](skills/guidance/game_master.md)
- [引擎实现契约](implementation/engine-contract.md)、[来源与版本差异](implementation/sources.md)、`ui/layout.yaml`、`tests/scenarios.yaml`

## 范围和约定

已确认的平台要求（150 字游戏发言、400 字闲聊、250 字旁白、3 分钟自由补充、两轮阵营投票、单 WebSocket、后端 Agent、隐藏信息隔离）继续有效。本包补充的 6–12 人版型、胜负政策、技能细则、计时、平票裁决、无遗言/警长/自爆、20 天和局上限是首版建议规则；尚未经用户逐项确认及平衡性测试。需变更时同时更新定义、文档、测试和版本。

建议目录：将 `werewolf/` 整体放入项目约定的 `games/` 或后端游戏包注册目录。运行时规则由受信任的固定代码执行，YAML 作为待映射的结构化规范；不可让 LLM 裁决。没有新增包依赖、图片资源或数据库要求。
