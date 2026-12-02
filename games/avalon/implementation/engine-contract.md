# AvalonAdapter 与固定代码实现契约

本文件为开发规格，不是已运行的代码。Codex 首先检查已实现的狼人杀及通用接口，保留其行为并扩展必要机制；字段名可映射到实际代码。禁止为阿瓦隆复制房间、WebSocket、聊天、Agent Runtime 或整套主持人架构。不得借新游戏更换技术栈或增加数据库。

## 1. 注册、版型、生命周期

GameRegistry 注册 `avalon` 与对应知识包，验证所有12个版型：人数、阵营数、独特角色数量、梅林/刺客各1、任务规模、失败阈值。房主在等待阶段选择板子；真人AI均占座，GM不占座。每局冻结 game_id、board_id、rule_version、seat_order。初始队长由服务器 RNG 随机，独立于房主；随机角色及队长支持测试注入 RNG，不向客户端公开牌序或种子。开局要求人数准确及准备完毕。

内部状态建议：session_id, board_id, rule_version, phase_instance_id, revision, seat_order, players（role/faction）, authorized_initial_knowledge, leader_seat, quest_index, proposal_index, rejection_count, pending_team, approved_team, team_vote_instance, quest_card_instance, team_proposal_history, quest_history, success_count, fail_count, final_evil_channel_id, pending_assassin_request, assassination_target, winner, reason。没有常规 alive/dead 分支；若平台通用 Player 有 alive 字段，本游戏一直保持参与资格，不渲染淘汰控件。

普通游戏轮次 = quest_index，提案 = proposal_index，语义与狼人杀 day 不同。每次任务/提案/阶段/行动请求生成独立ID。离席保持本局座位和身份，主动退出后的无响应按该游戏兜底处理；房主转让不改变游戏队长。再来一局清空全部对局状态、旧任务和Agent短期/策略记忆，保留房间人格、闲聊等。

## 2. 授权视图与信息隔离

实现/映射 GameAdapter：get_public_view、get_player_view、get_legal_actions、get_player_objectives、get_available_tools、get_rule_sections、format_public_event、get_round_summary_data。

- 公共视图：版型及角色数量、座位、队长、当前任务编号/规模/阈值、提案编号、连续拒绝计数、锁定队伍、当前公开阶段、已结束组队票、任务匿名牌数及计分。未关闭的票仅可见聚合提交进度，不可见个人选项。不得公开实际角色、初始私密知识、任务牌归属、私密频道成员、非法选择原因中的秘密身份信息。
- 私人视图：自身身份与阵营、开局授权集合（严格按 skills 文档）、自己的已提交选择和当前合法请求、自己的合法历史、终局反方频道（仅授权时）。派西维尔候选不附角色类型、键名、固定顺序或图标差异。其他反方开局不知道奥伯伦；梅林知道奥伯伦、看不到莫德雷德；反方队友只给阵营信息，不给角色映射。
- 第3次成功后才对反方追加完整反方座位集合和私密讨论；奥伯伦也在其中。正方公共视图仍不含反方名单，刺客身份不因工具加载/提示泄露。刺杀候选仅送刺客，不能通过广播向普通玩家发送。公开事件不携带身份选择依据或逐人任务牌；终局前私密信息不出现在房主的 REST、WS、Store、日志/摘要、Tool 结果中。
- 公共旁白使用公共投影；如 GM 内部有受限私有任务，隔离其输入/输出，禁止私有内容进入公共模型调用。建议首版固定系统处理全部私密情报，智能GM仅读公开知识。授权工具绑定调用主体，不相信客户端或模型传入 actor_id。规则文本不授予工具权限。
- 任务牌关闭前公众只见提交总数（或不显示），不见提交者、超时身份、顺序、可用选项、模型任务进度。自身私密恢复可显示自己牌；终局也默认不披露他人逐张牌。队伍票关闭后才公开个人票与超时来源。私有事件/序列不得通过公共序号跳变泄漏。

## 3. 统一行动接口与动态 Tool

复用 ActionRequest/ActionDispatcher，建议字段 request_id, game_session_id, phase_instance_id, actor_id（服务端绑定）, quest_index, proposal_index, action_type, legal_options, deadline, required。每房间串行提交、同一请求幂等；提交时再次验证会话、版型、阶段实例、资格、选项、时间与暂停状态。过期模型结果/重复请求不重复执行；禁止异步模型调用持有状态锁。先收集并在关闭时结算，不能根据谁先响应暴露选项。

| 行动 | 建议 Tool | 参数 | 合法资格 |
|---|---|---|---|
| SPEECH_SEND | send_game_message | content | 当前顺序/补充资格 |
| SPEECH_FINISH/SKIP | end_speech / skip_speech | 无 | 当前顺序发言者 |
| DISCUSSION_FINISH/REOPEN | finish_discussion / reopen_discussion | 无 | 当前讨论授权，未关闭 |
| TEAM_PROPOSE | propose_team | member_ids[] | 当前队长，人数与唯一性合法 |
| TEAM_VOTE | submit_team_vote | voting_id, choice=APPROVE/REJECT | 所有座位，当前已锁定提案 |
| QUEST_CARD | submit_quest_card | quest_action_id, choice=SUCCESS/FAIL | 批准队员，正方只可SUCCESS |
| CHANNEL_SEND | send_channel_message | channel_id, content | 终局授权反方讨论 |
| ASSASSINATE | assassinate | target_id | 最终选择阶段的刺客，合法候选 |
| ROLE_ACK | acknowledge_role | request_id | 自身角色确认；AI可固定代码自动确认，无需LLM |

可将 TEAM_VOTE 映射为现有 submit_vote，QUEST_CARD 映射为通用秘密行动；关键是不同投票策略及结果公开权限。投票历史工具 get_vote_history 返回已结算的全员组队票、任务历史工具 get_quest_history 返回匿名结果；get_team_proposals 返回同任务提案与表决记录。get_round_messages(round_id, proposal_id?, speech_stage?, cursor?, limit?) 复用轮次档案。get_evidence 必须执行相同授权。当前规则信息由 GameSkillLoader 以注册文档 ID 查询，不允许任意路径。Agent ToolResolver 动态加载队长/投票/任务/终局专属操作；不提供狼人杀查验、攻击、淘汰、夜间技能等工具。

## 4. 确定性结算与阶段转移

按 `definition.yaml` 和 [流程](../skills/references/game_flow.md) 执行。以下为关键伪代码（非直接可运行）：

```text
on_team_ballot_closed:
    fill_missing(REJECT)  # 标注来源为timeout
    approved = approve_count * 2 > seat_count
    persist_and_publish_team_vote_once()
    if approved:
        rejection_count = 0
        freeze_team_and_open_quest_cards()
    else:
        rejection_count += 1
        if rejection_count == 5: finish(EVIL, FIVE_REJECTIONS)
        else: rotate_leader(); proposal_index += 1; open_discussion()

on_quest_cards_closed:
    fill_missing(SUCCESS)  # 不公开个人兜底来源
    fails = count(FAIL)
    failed = fails >= board.quest_fail_thresholds[quest_index - 1]
    persist_aggregate_and_increment_score_once(failed)
    if fail_count == 3: finish(EVIL, THREE_FAILED_QUESTS)
    elif success_count == 3: open_final_evil_discussion()
    else:
        quest_index += 1; proposal_index = 1; rejection_count = 0
        rotate_leader(); start_sequential_speech()

on_final_discussion_closed:
    revoke_channel_write_access(); open_assassin_selection()
on_assassination_closed:
    if no_valid_target: finish(GOOD, ASSASSINATION_TIMEOUT)
    elif target.role == MERLIN: finish(EVIL, MERLIN_ASSASSINATED)
    else: finish(GOOD, ASSASSINATION_MISSED)
```

每次关闭/记分/轮转由固定代码原子化；定时器与最后一次提交竞态只结算一次。初次任务提案使用全员固定座位发言+180秒补充；拒绝重提仅补充。队长组队超时由固定代码 RNG 从全体座位无放回抽足人数（均匀、与阵营无关），标明系统代选，随后正常表决。队员好人不能提交FAIL，即使请求伪造；7人以上仅任务4阈值2，不能将任务5错误设为2。刺杀超时判正方胜；无随机刺杀。拒绝五次与任务失败三次立即结束，无刺杀。完整计时及退出条件见 [规则](../skills/references/rules.md)。

暂停应冻结全部游戏倒计时、拒绝游戏写入并失效化/取消旧模型任务；继续重新生成有效调度，保留已合法提交、未结束请求和剩余时间。不等待闲聊、摘要或旁白完成。后端用单调时钟计算剩余；客户端显示仅为视图。断线保留座位、队长和投票资格；快照含本人授权选择、尚未关闭的请求、计时、公开投票和匿名任务历史。

## 5. Agent Scheduler、记忆与主持

沿用 Sequential / Interactive / Parallel 三模式。顺序发言按固定座位；每人90秒、最多3条/450字。自由补充180秒、全员确认提前结束，允许撤销确认；调度器有界地分配发言/确认机会，避免AI无限互聊；拒绝重提不重新进行顺序发言。组队任务只调度队长，所有其他玩家等待；批准票所有AI可并发，使用相同公开快照及各自私有授权视图；任务牌只调度批准队员，使用各自授权选择。好人的唯一合法SUCCESS可由固定代码代为提交（或调用Agent），但不得让其处理速度、对外进度暴露阵营；所有公开结果统一在关闭时结算。终局先反方有界互动，再只调度刺客选择。模型失败沿用本游戏超时策略，不让模型或GM裁决。

ContextManager：当前任务/提案、队长、合法行动、版型阈值、已公开组队票、匿名任务记录、公开局势摘要、近期原始轮次及私有知识。SummaryService 固定异步触发；共享公开摘要只用公开事件与聊天，私有策略独立，最终反方讨论单独授权摘要。证据引用 msg/event ID；增量摘要不覆盖最新客观状态。历史轮次标签按任务，提案是子索引。Agent 不读取其他游戏包或闲聊。规则查询、工具结果和摘要均受 Token 预算。重新开始或切换游戏后旧任务不能提交。

System GM 发送必要公告；NarrationService 仅渲染公开事实（≤250字）；GM Agent 可受限查询规则、提醒及解释，不可修改名单、票、任务结果、胜负或刺杀对象。所有关键 UI 事件及结算不等待LLM。

## 6. 事件与 UI

建议语义（适配已有统一 envelope）：ROLE_ASSIGNED / PRIVATE_KNOWLEDGE（仅本人）、QUEST_STARTED、LEADER_CHANGED、DISCUSSION_OPENED、TEAM_SELECTION_REQUIRED（仅队长）、TEAM_PROPOSED、TEAM_VOTE_REQUIRED（全体定向）、TEAM_VOTE_RESULT（关闭后公共）、TEAM_REJECTED、QUEST_CARD_REQUIRED（批准队员定向）、QUEST_RESULT（聚合公开）、ASSASSINATION_STARTED（公共）、FINAL_EVIL_CHANNEL_OPENED（授权反方）、ASSASSIN_SELECTION_REQUIRED（仅刺客）、GAME_FINISHED（公共）。公共的任务进度不可携带私密请求列表。错误信息避免以合法动作差异泄露他人角色。

UI 复用 RoomView、角色卡、聊天、投票历史、房主控制、规则阅读器与结算弹窗；追加任务计分板（5个位置、各自所需人数/失败阈值/结果）、队长与第几次提案标记、连续拒绝轨（0–5）、队长多选名单弹窗、全员赞成/反对弹窗、队员秘密出牌弹窗、任务历史（仅总牌数）、终局反方讨论与刺客独立选择。没有常规淘汰或夜晚 UI。公共玩家列表不展示对方手牌、角色或秘密动作状态。终局确认/再来一局保持平台通用行为。参照 [UI契约](../ui/layout.yaml)。

## 7. 验收与非目标

实现所有 [验收场景](../tests/scenarios.yaml)，测试本游戏全真人、真人AI混合、不同房间并行及狼人杀回归；真实模型表现另行验证。优先复用已有通用接口，仅在缺失时增加通用机制。不假设现有 Schema 与此包完全一致。无湖中仙女、剧情牌、角色自定义、任务乱序、常规反派私聊。不要用 eval、任意代码执行或自然语言判定胜负。版型平衡、计时及超时兜底为平台建议，需实测后调整并版本化。
