"""阿瓦隆适配器：组队、匿名任务牌、角色授权与刺杀结算，共用平台发言和票箱。"""

import random
import time
from collections import Counter
from collections.abc import Callable

from .engine import (
    ActionValue,
    Data,
    GameEngine,
    Options,
    SpeechEngine,
    VotingEngine,
    require,
)
from .packages import GamePackage

PHASES = {
    "role_ack": "确认身份",
    "speech": "顺序发言",
    "open": "自由补充",
    "select": "队长组队",
    "approval": "组队表决",
    "cards": "任务出牌",
    "final_discuss": "终局讨论",
    "assassin": "刺客选择",
    "finished": "结算",
}
LABELS = {
    "ack_role": "确认身份",
    "propose_team": "提交队伍",
    "vote": "提交组队票",
    "quest_card": "提交任务牌",
    "assassinate": "确认刺杀目标",
}
CHOICES = {"APPROVE": "赞成", "REJECT": "反对", "SUCCESS": "成功", "FAIL": "失败"}


def validate_boards(package: GamePackage) -> None:
    """注册前校验版型，不允许错误任务规模或缺少终局所需的身份。"""
    boards, roles = package.definition["boards"], package.definition["roles"]
    require(
        set(boards)
        == {f"av_{n}{suffix}" for n in range(5, 11) for suffix in ("", "_basic")},
        "阿瓦隆版型不完整",
    )
    sizes = {5: [2, 3, 2, 3, 3], 6: [2, 3, 4, 3, 4], 7: [2, 3, 3, 4, 4]}
    for key, board in boards.items():
        n = board["player_count"]
        counts = board["role_counts"]
        basic = key.endswith("_basic")
        # 固定进阶版的特殊角色不能被同阵营角色替换，即使人数和阵营总数相同。
        expected_roles = {"merlin", "assassin", "loyal_servant"}
        if basic:
            expected_roles.add("minion")
        else:
            expected_roles.update(("percival", "morgana"))
            if n in (7, 10):
                expected_roles.add("oberon")
            if n >= 8:
                expected_roles.add("mordred")
        evil = sum(
            count for role, count in counts.items() if roles[role]["faction"] == "evil"
        )
        require(
            key == f"av_{n}" + ("_basic" if basic else "")
            and board["variant"] == ("basic" if basic else "advanced")
            and board["evil_count"] == evil == (2 if n <= 6 else 4 if n == 10 else 3)
            and board["good_count"] == n - evil
            and counts.get("merlin") == counts.get("assassin") == 1
            and all(not roles[r]["unique"] or count == 1 for r, count in counts.items())
            and set(counts) == expected_roles
            and board["quest_team_sizes"] == sizes.get(n, [3, 4, 4, 5, 5])
            and board["quest_fail_thresholds"] == [1, 1, 1, 2 if n >= 7 else 1, 1],
            "阿瓦隆版型人数、角色或任务配置无效",
        )


class AvalonAdapter(GameEngine):
    """一局独享身份、票箱和历史。只通过 view/request 输出按座位授权的数据。"""

    def __init__(
        self,
        package: GamePackage,
        board_id: str,
        seats: list[str],
        rng: random.Random | None = None,
        clock: Callable[[], float] = time.monotonic,
    ):
        super().__init__(seats, clock)
        self.package, self.board_id = package, board_id
        self.rules = package.definition
        self.board = self.rules["boards"][board_id]
        require(
            len(set(seats)) == len(seats) == self.board["player_count"],
            "人数与版型不符",
        )
        self.rng = rng or random.SystemRandom()
        deck = [
            role
            for role, count in self.board["role_counts"].items()
            for _ in range(count)
        ]
        self.rng.shuffle(deck)
        self.roles = dict(zip(seats, deck, strict=True))
        self.evil = [
            p for p in seats if self.rules["roles"][self.roles[p]]["faction"] == "evil"
        ]
        self.leader = self.rng.choice(seats)
        self.proposal = 1
        self.rejections = 0
        self.team: list[str] = []
        self.quests: list[Data] = []
        self.proposals: list[Data] = []
        self.acknowledged: set[str] = set()
        self.speaker_index = 0
        self.speech = SpeechEngine([])
        self.box = VotingEngine([], [], None, True)
        self.statements: Counter[str] = Counter()
        self.ballot_watermark = 0
        self.reason = ""
        self.final_channel_opened = False
        self.enter("role_ack", self.rules["timers"]["role_ack_seconds"])
        self.emit("system", "请查看本人的身份与初始情报，然后确认。")

    def round_fields(self) -> Data:
        return {
            **super().round_fields(),
            "proposal": self.proposal,
            "stage": self.phase,
        }

    def speech_progress(self) -> float:
        return (self.round_index - 1) / 4

    @property
    def team_size(self) -> int:
        return self.board["quest_team_sizes"][self.round_index - 1]

    @property
    def threshold(self) -> int:
        return self.board["quest_fail_thresholds"][self.round_index - 1]

    def seat(self, player: str) -> str:
        return f"{self.seats.index(player) + 1}号"

    def rotate(self) -> None:
        self.leader = self.seats[(self.seats.index(self.leader) + 1) % len(self.seats)]

    def start_quest(self) -> None:
        """每项新任务从首席发言；同任务重提只进入补充讨论。"""
        self.speaker_index = 0
        self.start_speaker(announce=False)
        self.emit(
            "system",
            f"任务{self.round_index}开始，{self.seat(self.leader)}任队长，需选{self.team_size}名队员，{self.threshold}张失败牌使任务失败。",
        )
        self.emit("system", f"请{self.seat(self.seats[0])}发言。")

    def start_speaker(self, *, announce: bool = True) -> None:
        speaker = self.seats[self.speaker_index]
        policy = self.rules["speech_policy"]["sequential"]
        self.speech = SpeechEngine([speaker], policy["max_total_chars_per_player"])
        self.statements.clear()
        self.enter("speech", policy["timeout_seconds"])
        if announce:
            self.emit("system", f"请{self.seat(speaker)}发言。")

    def open_discussion(self, *, final: bool = False) -> None:
        participants = self.evil if final else self.seats
        if final:
            self.final_channel_opened = True
            policy = self.rules["assassination"]
            seconds, limit = (
                policy["discussion_seconds"],
                policy["discussion_max_chars_per_player"],
            )
        else:
            speech = self.rules["speech_policy"]
            policy = speech[
                "open_discussion"
                if self.proposal == 1
                else "rejected_proposal_discussion"
            ]
            seconds, limit = (
                policy["timeout_seconds"],
                policy["max_total_chars_per_player"],
            )
        self.speech = SpeechEngine(participants, limit)
        self.statements.clear()
        self.enter("final_discuss" if final else "open", seconds)
        self.emit(
            "system",
            "三项任务成功，进入最终刺杀阶段。"
            if final
            else f"第{self.proposal}次提案，自由补充后由{self.seat(self.leader)}组队。",
        )
        if final:
            self.emit(
                "faction",
                "反方讨论已开启，所有反方成员可在此发言。",
                self.evil,
                feed="channel",
            )

    def end_speech(self) -> None:
        if self.phase == "speech":
            self.speaker_index += 1
            if self.speaker_index < len(self.seats):
                self.start_speaker()
            else:
                self.open_discussion()
        elif self.phase == "final_discuss":
            self.emit(
                "faction", "终局讨论已结束。", self.evil, feed="channel", closed=True
            )
            self.enter("assassin", self.rules["assassination"]["decision_seconds"])
            self.emit("system", "终局讨论已结束，等待刺客选择。")
        else:
            self.enter("select", self.rules["team_selection"]["timeout_seconds"])
            self.emit(
                "system", f"请{self.seat(self.leader)}选择{self.team_size}名队员。"
            )

    def propose(self, team: list[str], *, automatic: bool = False) -> None:
        # 名单按固定座位公布，队长选人的点击顺序没有规则含义。
        self.team = [p for p in self.seats if p in team]
        self.box = VotingEngine(self.seats, ["APPROVE", "REJECT"], None, True)
        self.enter(
            "approval", self.rules["voting"]["team_approval"]["ballot_timeout_seconds"]
        )
        source = (
            "组队超时，系统随机选队" if automatic else f"{self.seat(self.leader)}提名"
        )
        self.emit(
            "system", f"{source}：{'、'.join(map(self.seat, self.team))}。请全员表决。"
        )
        self.proposals.append(
            {
                "round": self.round_index,
                "proposal": self.proposal,
                "team": self.team.copy(),
                "leader": self.leader,
                "automatic": automatic,
            }
        )
        self.ballot_watermark = len(self.events)

    def close_approval(self) -> None:
        """严格过半才通过。只在封票时公开选民明细，超时票保留来源。"""
        missing = [p for p in self.seats if p not in self.box.votes]
        votes = {p: self.box.votes.get(p, "REJECT") for p in self.seats}
        yes = sum(v == "APPROVE" for v in votes.values())
        approved = yes * 2 > len(self.seats)
        details = "，".join(
            f"{self.seat(p)}{'超时反对' if p in missing else CHOICES[v]}"
            for p, v in votes.items()
        )
        no = len(self.seats) - yes
        outcome = (
            f"{yes}票赞成、{no}票反对（主动{no - len(missing)}、超时计入{len(missing)}），"
            f"队伍{'通过' if approved else '被否决'}。"
        )
        self.proposals[-1] = {
            **self.proposals[-1],
            "votes": votes,
            "timed_out": missing,
            "approved": approved,
        }
        self.emit(
            "votes",
            details + "。" + outcome,
            feed="votes",
            votes=votes,
            timed_out=missing,
            closed=True,
        )
        self.rejections = 0 if approved else self.rejections + 1
        if self.rejections == self.rules["rules"]["max_rejections_per_quest"]:
            reason = f"同一任务连续{self.rejections}次组队遭拒。"
            self.emit_round_result(
                f"第{self.round_index}项任务 · 组队失败",
                outcome,
                reason + "本任务没有执行。",
            )
            self.finish("反方胜利", reason)
            return
        self.emit("system", outcome)
        if approved:
            self.box = VotingEngine(self.team, ["SUCCESS", "FAIL"], None, True)
            self.enter(
                "cards", self.rules["voting"]["quest_cards"]["ballot_timeout_seconds"]
            )
            self.emit("system", "请获批队员秘密提交任务牌。")
            self.ballot_watermark = len(self.events)
        else:
            self.rotate()
            self.proposal += 1
            self.team = []
            self.open_discussion()

    def close_cards(self) -> None:
        """公开历史仅存汇总；每位队员只收到自己的牌与兜底情况。"""
        fails = sum(v == "FAIL" for v in self.box.votes.values())
        success = fails < self.threshold
        for p in self.team:
            choice = self.box.votes.get(p, "SUCCESS")
            source = "超时默认" if p not in self.box.votes else "已提交"
            self.emit(
                "private",
                f"任务{self.round_index}，你{source}{CHOICES[choice]}牌。",
                [p],
            )
        self.quests.append(
            {
                "round": self.round_index,
                "team": self.team.copy(),
                "success": success,
                "fail_cards": fails,
                "success_cards": len(self.team) - fails,
            }
        )
        # 使用本次获批提案的公开票数，和匿名任务牌分别展示。
        votes = self.proposals[-1]["votes"]
        yes = sum(v == "APPROVE" for v in votes.values())
        self.emit_round_result(
            f"第{self.round_index}项任务结算",
            f"任务{self.round_index}{'成功' if success else '失败'}：{len(self.team) - fails}张成功牌、{fails}张失败牌。",
            f"第{self.proposal}次组队表决：{yes}票赞成、{len(votes) - yes}票反对。本任务需要{self.threshold}张失败牌才会失败。",
        )
        self.box = VotingEngine([], [], None, True)
        successes = sum(q["success"] for q in self.quests)
        if (
            len(self.quests) - successes
            == self.rules["rules"]["evil_failures_required"]
        ):
            self.finish("反方胜利", "三项任务失败。")
        elif successes == self.rules["rules"]["good_successes_required"]:
            self.open_discussion(final=True)
        else:
            self.round_index += 1
            self.proposal = 1
            self.team = []
            self.rotate()
            self.start_quest()

    def finish(self, winner: str, reason: str) -> None:
        self.winner, self.reason = winner, reason
        self.enter("finished", 0)
        self.emit("result", f"{winner}。{reason}", closed=True)

    def legal(self, actor: str) -> Options:
        """同一授权清单驱动浏览器与模型，任务牌和刺杀候选始终逐人生成。"""
        if actor not in self.roles:
            return {}
        if self.phase == "role_ack" and actor not in self.acknowledged:
            return {"ack_role": [""]}
        if (
            self.phase in {"speech", "open", "final_discuss"}
            and actor in self.speech.speakers
        ):
            if actor in self.speech.finished:
                return {"reopen": [""]}
            actions: Options = {"finish": [""]}
            if (
                self.statements[actor] < 3
                and self.speech.lengths[actor] < self.speech.limit
            ):
                actions["channel" if self.phase == "final_discuss" else "speak"] = None
            if self.phase == "speech" and not self.statements[actor]:
                actions["skip"] = [""]
            return actions
        if self.phase == "select" and actor == self.leader:
            return {
                "propose_team": {
                    "kind": "seats",
                    "candidates": self.seats.copy(),
                    "count": self.team_size,
                }
            }
        if self.phase in {"approval", "cards"}:
            choices = self.box.options(actor)
            if choices and self.phase == "cards" and actor not in self.evil:
                choices = ["SUCCESS"]
            return (
                {("vote" if self.phase == "approval" else "quest_card"): choices}
                if choices
                else {}
            )
        if self.phase == "assassin" and self.roles[actor] == "assassin":
            return {"assassinate": [p for p in self.seats if p not in self.evil]}
        return {}

    def request(self, actor: str) -> Data | None:
        req = super().request(actor)
        if req:
            req["labels"] = {op: LABELS[op] for op in req["options"] if op in LABELS}
            if self.phase in {"select", "approval", "cards", "assassin"}:
                req["dialog_title"] = PHASES[self.phase]
                req["retry_on_failure"] = True
        return req

    def apply(self, actor: str, op: str, value: ActionValue) -> None:
        if isinstance(value, list):
            self.propose(value)
        elif op == "ack_role":
            self.acknowledged.add(actor)
            if len(self.acknowledged) == len(self.seats):
                self.start_quest()
        elif op in {"speak", "channel"}:
            self.speech.record(actor, value)
            self.statements[actor] += 1
            private = op == "channel"
            self.emit(
                "faction" if private else "speech",
                value,
                self.evil if private else None,
                feed="channel" if private else "public",
                speaker=actor,
            )
        elif op == "reopen":
            self.speech.finished.remove(actor)
        elif op in {"finish", "skip"}:
            self.speech.finished.add(actor)
            if len(self.speech.finished) == len(self.speech.speakers):
                self.end_speech()
        elif op in {"vote", "quest_card"}:
            self.box.cast(actor, value)
            if self.box.complete:
                if op == "vote":
                    self.close_approval()
                else:
                    self.close_cards()
        elif op == "assassinate":
            hit = self.roles[value] == "merlin"
            self.finish(
                "反方胜利" if hit else "正方胜利",
                f"刺客选择了{self.seat(value)}，{'命中' if hit else '未命中'}梅林。",
            )

    def on_timeout(self) -> None:
        """每个超时出口推进一次；系统随机选队与阵营无关，刺杀不代选。"""
        if self.phase == "role_ack":
            self.start_quest()
        elif self.phase in {"speech", "open", "final_discuss"}:
            self.end_speech()
        elif self.phase == "select":
            self.propose(self.rng.sample(self.seats, self.team_size), automatic=True)
        elif self.phase == "approval":
            self.close_approval()
        elif self.phase == "cards":
            self.close_cards()
        elif self.phase == "assassin":
            self.finish("正方胜利", "刺客未在时限内选择目标。")

    def knowledge(self, actor: str) -> tuple[str, list[str]]:
        """按座位排序，避免通过角色顺序区分派西维尔的候选人。"""
        role = self.roles[actor]
        if role == "merlin":
            return "可见反方", [p for p in self.evil if self.roles[p] != "mordred"]
        if role == "percival":
            return "梅林或莫甘娜", [
                p for p in self.seats if self.roles[p] in {"merlin", "morgana"}
            ]
        if actor in self.evil and role != "oberon":
            return "已知反方队友", [
                p for p in self.evil if p != actor and self.roles[p] != "oberon"
            ]
        return "", []

    def view(self, actor: str | None) -> Data:
        """先构造公开投影，再追加本人的行动、已投选项及角色知识。"""
        public: Data = {
            "session": self.id,
            "board": self.board_id,
            "version": self.package.manifest["version"],
            **self.round_fields(),
            "phase": PHASES[self.phase],
            "winner": self.winner,
            "events": self.history(actor),
            "paused": self.paused_at is not None,
            "request": None,
            "mission": {
                "leader": self.leader if self.phase != "role_ack" else "",
                "rejections": self.rejections,
                "proposal": self.proposal,
                "team": self.team.copy(),
                "sizes": self.board["quest_team_sizes"],
                "thresholds": self.board["quest_fail_thresholds"],
                "history": self.quests.copy(),
                "proposals": self.proposals.copy(),
            },
        }
        if self.winner:
            public.update(reveal=self.roles.copy(), result_reason=self.reason)
        elif self.paused_at is None:
            public["deadline"] = self.epoch_offset + self.deadline
        else:
            public["remaining"] = max(0, self.deadline - self.paused_at)
        if self.phase == "speech":
            public.update(
                speaker=self.seats[self.speaker_index], speech_order=self.seats.copy()
            )
        elif self.phase == "open":
            public.update(
                finished_count=len(self.speech.finished), speaker_count=len(self.seats)
            )
        elif self.phase == "approval":
            public["mission"]["submitted"] = len(self.box.votes)
        if actor is None or actor not in self.roles:
            return public
        label, known = self.knowledge(actor)
        public.update(
            role=self.roles[actor],
            role_details=["阵营：" + ("反方" if actor in self.evil else "正方")],
            request=self.request(actor),
        )
        # 连选项文案也按本人权限提供；旁观任务的玩家看不到其他队员的牌面。
        if self.phase in {"approval", "cards"} and public["request"]:
            options = public["request"]["options"]
            choices = options.get("vote" if self.phase == "approval" else "quest_card")
            if isinstance(choices, list):
                public["choice_labels"] = {
                    choice: CHOICES[choice] for choice in choices
                }
        if label:
            public.update(team_label=label, team=known)
        if actor in self.evil and self.final_channel_opened:
            if known:
                public["role_details"].append(
                    f"开局已知队友：{'、'.join(map(self.seat, known))}"
                )
            public.update(team=self.evil.copy(), team_label="终局反方成员")
            public["channel_history_label"] = "已授权的终局讨论"
            if self.phase == "final_discuss":
                public.update(
                    meeting=self.phase,
                    meeting_title="反方终局讨论",
                    pending_speakers=[
                        p for p in self.evil if p not in self.speech.finished
                    ],
                    finish_hint="全员确认后由刺客选择目标。",
                )
        if self.phase in {"approval", "cards"} and actor in self.box.votes:
            own = self.box.votes[actor]
            public.update(own_vote=own, choice_labels={own: CHOICES[own]})
        return public

    def agent_view(self, actor: str) -> Data:
        view = self.view(actor)
        mission = view["mission"]
        proposals = mission["proposals"]
        # 查询表只来自这位玩家的快照。长局默认只带最近两次提案，其余按任务索取。
        view["record_queries"] = {
            "get_team_proposals": ("读取指定任务的公开提案和队长", proposals),
            "get_vote_history": (
                "读取指定任务已经封票的公开组队票",
                [p for p in proposals if "approved" in p],
            ),
            "get_quest_history": (
                "读取指定任务的匿名结果和执行队伍",
                mission["history"],
            ),
        }
        mission["proposals"] = proposals[-2:]
        if self.phase in {"approval", "cards"}:
            # 并发决策基于开票时的记录，其他人的提交进度不会影响模型选择。
            view["mission"].pop("submitted", None)
            view["events"] = [
                e.data
                for e in self.events[: self.ballot_watermark]
                if e.audience is None or actor in e.audience
            ]
        if self.phase == "approval" and view["request"]:
            # 使用冻结的授权投影，传入座号而非内部 ID；未封票的选择不进入模型。
            completed = [p for p in proposals if "approved" in p]
            statements = [
                e
                for e in view["events"]
                if e["kind"] == "speech" and e["round"] == self.round_index
            ]
            view["direct_choice"] = {
                "guide": self.package.read("team_vote"),
                "facts": {
                    "版型": self.board["name"],
                    "公开角色数量": {
                        self.rules["roles"][role]["name"]: count
                        for role, count in self.board["role_counts"].items()
                    },
                    "你的座位": self.seat(actor),
                    "身份": self.rules["roles"][view["role"]]["name"],
                    "阵营": self.rules["roles"][view["role"]]["faction"],
                    "身份情报": {view["team_label"]: list(map(self.seat, view["team"]))}
                    if view.get("team_label")
                    else {},
                    "当前任务": self.round_index,
                    "本任务提案": self.proposal,
                    "此前连续否决": self.rejections,
                    "任务失败所需失败牌": self.threshold,
                    "队长": self.seat(self.leader),
                    "提名队伍": list(map(self.seat, self.team)),
                    "已结算任务": [
                        {
                            "任务": q["round"],
                            "队伍": list(map(self.seat, q["team"])),
                            "成功": q["success"],
                            "失败牌数": q["fail_cards"],
                        }
                        for q in mission["history"]
                    ],
                    "最近已封组队票": [
                        {
                            "任务": p["round"],
                            "提案": p["proposal"],
                            "队伍": list(map(self.seat, p["team"])),
                            "赞成": [
                                self.seat(s)
                                for s, v in p["votes"].items()
                                if v == "APPROVE"
                            ],
                            "主动反对": [
                                self.seat(s)
                                for s, v in p["votes"].items()
                                if v == "REJECT" and s not in p["timed_out"]
                            ],
                            "超时": list(map(self.seat, p["timed_out"])),
                        }
                        for p in completed[-2:]
                    ],
                    "近期玩家发言（未经证实）": [
                        f"{self.seat(e['speaker'])}：{e['text']}"
                        for e in statements[-5:]
                    ],
                },
            }
        return view
