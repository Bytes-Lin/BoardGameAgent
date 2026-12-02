# WerewolfAdapter 与固定代码实现契约

本文件是 Codex 的开发规格，而不是已有可执行代码。应优先复用平台既有接口，字段名允许映射但语义不能改变。狼人杀模块不直接管理 WebSocket、Agent 调用、房主权限或通用聊天。

## 1. 注册与状态

GameRegistry 注册 `werewolf`，校验版本、角色数量和全部必要规则；当前房间从 `ww_6` 至 `ww_12` 选择其一，首版固定角色组合而非任意编辑。GameSession 锁定版型版本；AI 与真人用相同玩家接口、身份抽取及行动资格，GM 不占席位。身份洗牌由服务器 RNG 完成，测试注入固定 RNG；种子与牌序不在活跃对局公开。

建议内部状态：session_id, board_id, rule_version, round_index, phase_instance_id, revision, seat_order, players（role, faction, alive）, night_snapshot, guard_last_target, witch_antidote_available, witch_poison_available, hunter_used, pending_night_actions, pending_reactions, voting_instances, event_history, winner/status。公开 `alive` 仅在规则规定公布时同步；夜间意图与未公开死亡不能从公共状态推断。所有写入由每房间串行 ActionDispatcher 完成；模型调用不持有状态锁。

## 2. Adapter 与授权视图

实现或映射 GameAdapter 的 `get_public_view`、`get_player_view`、`get_legal_actions`、`get_player_objectives`、`get_available_tools`、`get_rule_sections`、`format_public_event`、`get_round_summary_data`。公开视图含版型、座位、公开存活/发言/结果、公共轮次，不含真实角色、未公开技能、秘密票和隐藏阶段；自己的视图追加身份、己方合法私密结果，狼额外追加存活队友及授权历史。房主无额外游戏信息。淘汰玩家仅保留已授权历史及公开状态，停止获得未来狼队消息。公开规则文本不含实时身份数据。

后端私密子阶段不发公共阶段事件；定向通知只发授权接收人，不能通过通用房间广播携带秘密字段。公共序号不泄露私密消息数量。断线重连返回授权快照、当前行动请求、投票状态和剩余时间；未授权玩家不能用猜测 ID 查询历史。秘密频道不自动在结局公开。

## 3. 行动与 Tool 绑定

通用 ActionRequest 包含 request_id, session_id, phase_instance_id, actor_id（服务端绑定）, type, legal options, deadline, optional/required。真人走 WebSocket、AI 走 Tool，最终调用同一 ActionDispatcher。Action 类型及 Tool 名称为建议映射：

| 行动 | Tool/操作 | 参数 | 合法资格 |
|---|---|---|---|
| SPEECH_SEND | send_game_message | content | 当前发言资格 |
| SPEECH_FINISH/SKIP | end_speech / skip_speech | 无 | 当前顺序发言者 |
| DISCUSSION_FINISH/REOPEN | finish_discussion / reopen_discussion | 无 | 自由补充合格成员，阶段未关闭 |
| CHANNEL_SEND | send_channel_message | channel_id, content | 当前讨论权限 |
| VOTE | submit_vote | voting_id, ballot_round, target_id 或 PASS/ABSTAIN | 合格选民；选项合法 |
| GUARD | guard_player | target_id 或 PASS | 守卫夜间请求 |
| WITCH | use_potion | save/poison/pass, target_id（毒药） | 女巫夜间请求 |
| INSPECT | investigate_player | target_id 或 PASS | 预言家夜间请求 |
| HUNTER | hunter_shoot | target_id 或 PASS | 待结算的合法猎人反应 |

通用历史和规则工具仅返回本局授权信息。ToolResolver 仅暴露当前可用操作；执行时再次验证。角色不在版型或已失资格，不生成请求；Agent 不自行分配身份。所有目标、计票、药品和守卫限制、夜结算、胜负来自固定规则。`PASS`/`ABSTAIN` 为枚举，不伪装玩家 ID。第一轮投票迟到不得写第二轮；阶段关闭、暂停或新局后旧请求拒绝。投票确认不可改票（重试同请求幂等）。

## 4. 阶段、计时与并发

参照 [流程](../skills/references/game_flow.md) 及 [投票](../skills/references/voting.md)。公共首次发言固定座位；自由补充全员确认或180秒关闭，检查/提交原子化；淘汰不删除座位。秘密狼队讨论与投票在一个弹窗内，讨论可写、正式票子阶段只读；每轮 AI 获得有界讨论机会，投票按冻结授权视图并行。房主暂停冻结全部游戏倒计时，取消或失效化在途模型任务，恢复时按最新授权请求重调度；房主转让不重置游戏。断线玩家保留资格至超时。房主离开进行中对局时，不得删除其角色；本版保留离席座位并按超时策略处理（不自动新增 AI 或重分角色）。

夜间行动使用 `night_snapshot`；技能合法提交后记录意图并消耗一次性资源。批量结算得到有效死因集合，先原子标记死亡，再公开名单、发送当事人定向事件，接着处理猎人反应，最后胜负检查。公开放逐也先完成猎人反应。注意不能在阶段之间插入提前胜负判定导致猎人技能被吞。

## 5. 事件与 UI

复用平台统一事件/消息结构。建议事件语义：`ROLE_ASSIGNED`（私密）、`NIGHT_STARTED`（公开）、`ACTION_REQUESTED`（定向）、`VOTING_OPENED`（按权限）、`VOTING_ROUND_CLOSED`（按权限）、`INSPECTION_RESULT`（仅预言家）、`DAWN_ANNOUNCED`（公开出局名单）、`PLAYER_ELIMINATED`（公开状态变化，不含死因）、`PRIVATE_ELIMINATION_NOTICE`（定向）、`HUNTER_ACTION_RESOLVED`（仅实际开枪才公开）、`SPEECH_STARTED`、`DISCUSSION_OPENED`、`PUBLIC_VOTE_RESULT`、`GAME_FINISHED`。系统通知不等待 AI 旁白。禁止在公开错误信息或日志中输出秘密字段。

UI 采用通用组件：身份卡、头像存活状态、顺序发言/自由补充、轮次聊天、公开投票历史、阵营私密弹窗、角色行动选择、终局。当前应用浅深主题独立于游戏昼夜。秘密行动 UI/Tool 均由合法请求驱动。

## 6. Agent 上下文和摘要

GameSkillLoader 只索引当前游戏及规则版本；注入当前板子核心参数和角色指导，完整 Markdown 按文档 ID 查询。ContextManager 采用最近轮次原始消息+Token预算+公开局势摘要+授权实时状态+私有策略。SummaryService 固定异步触发，公开与狼队私密摘要分别生成；证据引用原消息/事件 ID，旧摘要加未覆盖原始增量，不阻塞推进。系统客观状态不由 LLM 摘要替代。GM 公开上下文只允许公开事实。闲聊全部排除。再来一局重置记忆及旧任务，保留房间与人格。

## 7. 校验与非目标

首版应支持所有7种人数板子并通过验收，不引入警长/自爆/第三阵营/遗言。默认20天无胜者和局防止全体放弃导致无限对局。不得通过 eval 或执行包内任意脚本实现规则。规则包的 YAML 是参考契约，平台通用 Schema 未定型时可由固定 Python 配置映射；不是运行成功的保证。场景测试与实际真人/AI混合对局通过后再发布版本。
