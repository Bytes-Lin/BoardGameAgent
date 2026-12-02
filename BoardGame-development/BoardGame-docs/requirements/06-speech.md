# 06 Speech Engine：顺序发言与自由补充

> 需求基线 v1.1（拆分整理） · 原总文档章节 7.3 · 实施阶段 P2 / P3
> 本模块关联验收：T08、T09、T10、T11、T19（详见 [15 开发与验收](15-delivery.md)）。

[返回项目说明与文档导航](../README.md)

## 模块边界

SpeechEngine 管理资格、队列、字数、结束状态和计时；AgentScheduler 只按合法机会调度。

## 需求规格

### Speech Engine：顺序发言 + 自由补充（已确认）

默认每个公开讨论轮次包含两个阶段：

1. **顺序发言**：按固定座位顺序依次发言。轮到自己时可发送多条消息，主动结束发言；无内容时可跳过。发言超时自动完成并转给下一位。建议单人 90 秒，每条 150 字，累计 450 字。
2. **自由补充**：顺序发言完成后统一开放给所有具备资格的玩家，允许回应、补充、解释，也允许不发言。**共享倒计时为 180 秒（3 分钟）**。每名玩家可点击“发言完毕”，AI 调用相应 Tool；全体有资格者确认后立即提前结束，否则在 180 秒时强制结束。正式结束前允许撤销确认继续发言。

维护三个概念：`seat_order`（原始座位列表，不删除出局玩家）、`eligible_speakers`（规则决定的发言资格）、`speech_queue`（本阶段剩余顺序队列，使用 deque）。出局后按规则从待发言队列中移除，但保留座位、身份、聊天、投票和结算记录。遗言或特殊发言不能简单用存活状态判断，应使用规则提供的 `can_speak`。

发言状态（待发言、发言中、已结束、跳过、超时等）与玩家列表绑定。自由补充显示倒计时、完成进度及“发言完毕/撤销确认”按钮。后端串行处理全员确认与发言请求，阶段一旦关闭不得重新开启旧阶段；如果没有合格发言者则直接推进。

```yaml
speech_policy:
  mode: sequential_then_open
  sequential:
    order: seat_order
    max_message_chars: 150
    max_total_chars_per_player: 450
    timeout_seconds: 90
    allow_skip: true
  open_discussion:
    enabled: true
    max_message_chars: 150
    timeout_seconds: 180
    finish_when_all_confirmed: true
    allow_withdraw_confirmation: true
  agent:
    max_messages_per_turn: 3
    max_open_discussion_messages: 3
    max_reply_depth: 2
```

180 秒为已确认默认值；90 秒、累计字数和 Agent 次数为此前建议值。机制还应支持 `sequential`、`open`、`disabled` 等模式，供游戏规则覆盖。暂停冻结计时，重连恢复剩余时间。自由补充结束后按规则进入下一阶段，并不默认所有游戏都进入淘汰投票。

## 实现补充与边界检查

以下是为 Codex 明确实现边界而整理的接口、边界条件与建议，未决参数仍以 [15 开发与验收](15-delivery.md) 为准。

- 顺序阶段从原始 `seat_order` 按 `can_speak` 过滤生成队列；每位玩家仅消费本次发言机会。完成、跳过、超时或失去资格后推进下一位，不删除原座位和历史。
- 自由补充使用本阶段合格玩家集合及完成集合。确认完成后禁用继续发送，允许在阶段关闭前撤销确认；AI 也使用同一操作，不能偷偷发言。
- **180 秒为已确认默认值**；最后一个合格玩家确认或计时到期时，原子关闭阶段，只发出一次推进事件。零合格玩家直接推进。离线玩家默认仍占资格直到重连、超时或规则取消资格。
- 发言按服务端真实消息序号记录，带 `speech_stage` 和 `speech_turn_id`；字数和次数均在服务端校验。前端显示进度、计时、当前发言者、发送/跳过/结束/撤销按钮。
- 顺序发言 90 秒、累计 450 字及 AI 发言次数为建议默认；自由补充累计上限待配置。具体游戏可选择不同 SpeechPolicy。

## 设计参考图

以下图片为根据对话方案重新绘制的静态参考，并非已实现的应用界面；示例人名、角色、票数与布局均不构成正式规则。

![Speech Engine｜固定顺序 + 3 分钟自由补充](../diagrams/speech-flow.png)

![顺序发言与180秒自由补充](../diagrams/speech-ui.png)

