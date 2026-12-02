# 05 确定性游戏引擎与统一行动协议

> 需求基线 v1.1（拆分整理） · 原总文档章节 7.1–7.2 · 实施阶段 P2
> 本模块关联验收：T07、T08、T09、T14、T16、T20、T23、T24、T30（详见 [15 开发与验收](15-delivery.md)）。

[返回项目说明与文档导航](../README.md)

## 模块边界

GameEngine / ActionDispatcher / ActionRouter；唯一权威游戏状态及规则执行者。

## 需求规格

### 引擎职责和边界

Game Engine 是唯一权威游戏状态的持有者。固定 Python 代码负责规则校验、身份分配、洗牌、行动、计票、技能效果、阶段转换、信息公开、胜负判定和异常处理。LLM 输出仅为发言、建议或结构化行动申请，不能直接修改游戏状态。

可复用机制：Phase Engine、Turn Engine、Speech Engine、Voting Engine、Role/Faction System、Action/Skill System、Mission System、Timer System、Result System、Notification System。按具体游戏启用，不要求所有游戏具有淘汰、昼夜或任务机制。

每个 Room 独立运行；同一房间的状态改变通过串行命令处理器或锁保护，避免同时投票、暂停、房主转让导致竞态。LLM 请求、文件 IO 和 WebSocket 广播不得长时间占用房间状态锁。状态提交后再分发事件，并保证慢客户端不会阻塞其他玩家。

### 统一玩家行动协议

真人与 AI 使用统一 Player 接口、ActionRequest、Action Dispatcher 和规则校验。玩家身份与控制器类型分离（Human / Agent），Game Engine 不直接调用模型。

```json
{
  "request_id": "actreq_001",
  "game_session_id": "game_001",
  "round_id": "round_02",
  "phase_instance_id": "phase_008",
  "player_id": "player_005",
  "action_type": "vote",
  "required": true,
  "timeout_seconds": 30,
  "allowed_actions": [
    {"type": "submit_vote", "targets": ["player_002", "player_003"]}
  ]
}
```

Action Router 将请求发给真人的前端弹窗/按钮，或交给 Agent Scheduler 处理。所有提交统一验证：会话、控制者、阶段、当前行动资格、目标合法性、次数、截止时间、暂停状态、重复提交。行动完成或超时后关闭请求；旧局、旧阶段、旧投票轮、暂停前的结果一律不得误执行。

事件及状态视图必须经过授权过滤。房主、普通玩家、AI 玩家、GM 和服务器部署者是不同信任边界；应用无法阻止拥有服务器本机管理权限的部署者读取其进程内存，因此不应宣称对部署者具备绝对防作弊能力。

## 实现补充与边界检查

以下是为 Codex 明确实现边界而整理的接口、边界条件与建议，未决参数仍以 [15 开发与验收](15-delivery.md) 为准。

- 引擎接收经过认证的玩家行动、计时事件和合法系统命令；产生新的状态、结构化事件、行动请求与结果。Agent 不能直接写状态。
- 统一 ActionRequest 包含身份、局次、阶段实例、合法选项、截止时间、必要性；游戏规则决定是否必须行动。真人和 AI 均进入相同校验路径。
- 建议每个阶段具有独立实例 ID 和有效代次；同名阶段在不同轮次也不可复用旧请求。暂停、结束、再来一局需使不再合法的任务失效。
- 不在房间锁内等待模型或网络 IO；状态更新与事件生成保持一致，后续异步分发。测试使用可控时钟和可注入随机数，确保规则判定可重现。
- 隐藏信息的发布时机、阶段结束条件、技能优先级、胜负条件必须来自已确认规则。没有完整规则时只实现机制和明确标记的测试游戏。

## 设计参考图

以下图片为根据对话方案重新绘制的静态参考，并非已实现的应用界面；示例人名、角色、票数与布局均不构成正式规则。

![统一行动协议：真人与 AI 共用引擎](../diagrams/engine-actions.png)

