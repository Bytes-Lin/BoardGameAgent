# 阿瓦隆（Avalon）游戏规则包 v0.1.0

本包用于 BoardGame 平台第二款内置桌游开发。经典《The Resistance: Avalon》5–10人规则为基础，包含基础/进阶共12个固定版型、8种角色。它是开发规格，不是已经可执行的插件；不包含第三方游戏美术资源或可执行脚本。

## Codex 实现入口

1. 先阅读既有平台代码及 `BoardGame-docs/README.md`、模块需求，核对狼人杀的实际注册、状态、事件、Adapter、UI 和 Tool 接口。
2. 阅读本包 [manifest.yaml](manifest.yaml)、[definition.yaml](definition.yaml)、[实现契约](implementation/engine-contract.md)、[规则](skills/references/rules.md)；按 [UI契约](ui/layout.yaml) 接入。
3. 复用通用房间、匿名会话、WebSocket、聊天、发言、投票、Agent Runtime、Summary、GM 三层架构。不要复制狼人杀整套模块，不要破坏原有对局。
4. 在通用机制缺失时扩展确定性接口（组队、匿名任务牌、刺杀、投票可见性），再实现 AvalonAdapter。YAML 为参考 Schema，字段可映射，语义必须一致；不需要为阿瓦隆重写通用 Agent。
5. 对照 [验收场景](tests/scenarios.yaml) 实现自动化测试，执行狼人杀回归、阿瓦隆全真人及 Mock LLM 混合对局；用真实模型另做体验验证。

## 首版范围

- 5–10人，房主选择固定版型；推荐首次测试 `av_7_basic`。进阶版角色组合为平台提案，并非官方规定的唯一组合。详见 [版型表](skills/references/boards.md)。
- 五个顺序任务，每个任务最多五次组队表决；好人三成功后进入刺杀，坏人三失败/连续五拒/刺中梅林获胜。
- 无常规淘汰、无昼夜循环、无普通任务期反派私聊。终局反派讨论后仅刺客一人提交目标。
- 暂不支持湖中仙女、任意任务顺序、扩展角色、任意自选身份组合。
- 发言90秒/人，首次提案之后180秒自由补充；同任务换队长仅180秒自由补充，保留同任务历史。组队/表决/任务牌/刺杀各30秒；超时策略见规则。此为平台适配，不是纸质版计时规则。

## 规则文件的权威边界

`definition.yaml` 与 `engine-contract.md` 是实现契约；Markdown 是与同版本契约一致的用户/Agent 知识。冲突应暂停该项开发并记录，不得让模型猜规则。当前对局固定 board_id、规则版本。规则来源与适配决策见 [sources.md](implementation/sources.md)。

## 目录

- `skills/SKILL.md`：游戏知识入口；`references/`：按章节查询的公开规则；`roles/`：角色规则；`guidance/`：Agent 指导。
- `implementation/`：固定代码契约及来源；`ui/`：界面配置；`tests/`：验收用例。

游戏包建议放在 `games/avalon/`（以实际项目的狼人杀游戏包路径为准）。不假设已经实现某一种 YAML 解释器；若平台使用 Python 注册，按已有方式显式注册。
