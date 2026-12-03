"""狼人杀固定规则适配器：只处理座位身份、昼夜流程、技能效果和版型胜负。"""

import random
import time
from collections import Counter
from collections.abc import Callable

from .engine import (
    ActionValue,
    Data,
    GameEngine,
    Options,
    RuleError,
    SpeechEngine,
    VotingEngine,
    require,
)
from .packages import GamePackage

WOLF_PHASES = {"wolf_discuss", "wolf_vote", "wolf_discuss_2", "wolf_vote_2"}
PRIVATE_PHASE_LABELS = {
    "guard": "守卫行动",
    "witch": "女巫行动",
    "seer": "预言家行动",
    "hunter": "猎人反应",
    "wolf_discuss": "狼队首轮讨论",
    "wolf_discuss_2": "狼队末轮讨论",
    "wolf_vote": "狼队首轮投票",
    "wolf_vote_2": "狼队末轮投票",
}
SKILL_LABELS = {
    "guard": "守护",
    "inspect": "查验",
    "pass": "放弃行动",
    "save": "使用解药",
    "poison": "使用毒药",
    "shoot": "开枪",
}
PUBLIC_LABELS = {
    "speech": "顺序发言",
    "open": "自由补充",
    "ballot": "公开投票",
    "runoff_speech": "平票发言",
    "runoff": "公开复投",
    "finished": "结算",
}


class WerewolfAdapter(GameEngine):
    """每次开局创建独立实例；RNG 和时钟可注入，所有规则均在服务端执行。"""

    def __init__(
        self,
        package: GamePackage,
        board_id: str,
        seats: list[str],
        rng: random.Random | None = None,
        clock: Callable[[], float] = time.monotonic,
    ):
        super().__init__(seats, clock)
        self.package = package
        self.board_id = board_id
        self.ballot_watermark = 0
        self.board = package.definition["boards"][board_id]
        self.wolf_policy = package.definition["voting"]["wolf"]
        self.vote_policy = package.definition["voting"]["public"]
        self.speech_policy = package.definition["speech_policy"]
        self.timers = package.definition["timers"]
        require(
            len(seats) == len(set(seats)) == self.board["player_count"],
            "人数与版型不符",
        )
        self.rng = rng or random.SystemRandom()
        cards = [r for r, n in self.board["role_counts"].items() for _ in range(n)]
        self.rng.shuffle(cards)
        self.roles = dict(zip(seats, cards, strict=True))
        self.alive = seats.copy()
        self.last_guard = ""
        self.antidote = self.poison = True
        self.hunter_used = False
        self.reacting = ""
        self.after_day = False
        self.wolf_end = 0.0
        self.runoff: list[str] = []
        self.queue: list[str] = []
        self.speech = SpeechEngine([])
        self.box = VotingEngine([], [], "", False)
        self._night()

    @property
    def day(self) -> int:
        """狼人杀的一昼夜对应平台的一轮。"""
        return self.round_index

    @day.setter
    def day(self, value: int) -> None:
        self.round_index = value

    def round_fields(self) -> Data:
        return {**super().round_fields(), "day": self.day}

    def speech_progress(self) -> float:
        return min(1.0, 2 * (1 - len(self.alive) / len(self.seats)))

    def seat(self, p: str) -> str:
        return f"{self.seats.index(p) + 1}号" if p in self.seats else p

    def role_actor(self, role: str) -> str:
        return next((p for p in self.night if self.roles[p] == role), "")

    def shift_deadlines(self, delta: float) -> None:
        super().shift_deadlines(delta)
        if self.phase in WOLF_PHASES:
            self.wolf_end += delta

    def _night(self) -> None:
        # 夜末才统一移除玩家，夜间全部候选和资格来自同一存活快照。
        self.night = self.alive.copy()
        self.wolves = [p for p in self.night if self.roles[p] == "werewolf"]
        self.good = [p for p in self.night if p not in self.wolves]
        self.guard = self.attack = self.toxin = ""
        self.saved = False
        self.emit("system", f"第{self.day}夜，请查看自己的行动。")
        if self.role_actor("guard"):
            self.enter("guard", self.timers["role_action_seconds"])
        else:
            self._wolves()

    def _wolves(self) -> None:
        self.wolf_end = self.clock() + self.wolf_policy["total_timeout_seconds"]
        self._wolf_round(second=False)

    def _wolf_round(self, second: bool) -> None:
        self.box = VotingEngine(self.wolves, self.good, "PASS", True)
        self.speech = SpeechEngine(self.wolves)
        duration = self.wolf_policy[
            "second_discussion_seconds" if second else "first_discussion_seconds"
        ]
        self.enter("wolf_discuss_2" if second else "wolf_discuss", duration)
        self.deadline = min(self.deadline, self.wolf_end)
        self.emit(
            "faction",
            "最后一轮狼队讨论" if second else "狼队讨论开始",
            self.wolves,
            feed="channel",
        )

    def _start_wolf_vote(self) -> None:
        """全狼确认或讨论超时都在此冻结讨论记录，正式票按原有独立票箱收取。"""
        second = self.phase == "wolf_discuss_2"
        duration = self.wolf_policy[
            "second_ballot_seconds" if second else "first_ballot_seconds"
        ]
        self.enter("wolf_vote_2" if second else "wolf_vote", duration)
        self.ballot_watermark = len(self.events)
        self.deadline = min(self.deadline, self.wolf_end)
        if self.clock() >= self.wolf_end:
            self._close_wolf_vote()

    def _close_wolf_vote(self) -> None:
        """首轮全员一致才提前通过；总时限优先，第二轮独立结算。"""
        votes = self.box.votes
        unanimous = self.box.complete and len(set(votes.values())) == 1
        self._report_votes(self.wolves)
        if self.phase == "wolf_vote" and not unanimous and self.clock() < self.wolf_end:
            self._wolf_round(second=True)
            return
        top = self.box.leaders(count_pass=True)
        target = self.rng.choice(top) if top else "PASS"
        self.attack = "" if target == "PASS" else target
        self.emit(
            "faction",
            "狼队决定：" + (self.seat(self.attack) or "空刀"),
            self.wolves,
            feed="channel",
            closed=True,
        )
        witch = self.role_actor("witch")
        if witch and (self.poison or self.antidote):
            self.enter("witch", self.timers["role_action_seconds"])
            if self.antidote:
                self.emit(
                    "private",
                    "原始狼刀：" + (self.seat(self.attack) or "空刀"),
                    [witch],
                )
            if set(self.legal(witch)) != {"pass"}:
                return
        self._seer()

    def _seer(self) -> None:
        if self.role_actor("seer") and len(self.night) > 1:
            self.enter("seer", self.timers["role_action_seconds"])
        else:
            self._dawn()

    def _dawn(self) -> None:
        """先计算所有有效死因，再一次更新存活集合；毒杀始终取消猎人反应。"""
        deaths: dict[str, set[str]] = {}
        if self.attack:
            guarded = self.guard == self.attack
            collides = self.board["guard_antidote_collision"] == "both_fail"
            if (not guarded and not self.saved) or (
                guarded and self.saved and collides
            ):
                deaths[self.attack] = {"attack"}
        if self.toxin:
            deaths.setdefault(self.toxin, set()).add("poison")
        names = "、".join(self.seat(p) for p in self.seats if p in deaths)
        self.emit(
            "system",
            "天亮了，昨夜出局：" + names if names else "天亮了，昨夜是平安夜。",
        )
        self._eliminate(deaths, day_end=False)

    def _eliminate(self, deaths: dict[str, set[str]], day_end: bool) -> None:
        self.after_day = day_end
        self.alive = [p for p in self.alive if p not in deaths]
        self.reacting = ""
        for p, causes in deaths.items():
            self.emit("eliminated", "你已出局。", [p])
            if (
                self.roles[p] == "hunter"
                and "poison" not in causes
                and not self.hunter_used
            ):
                self.reacting = p
        if self.reacting and self.alive:
            self.enter("hunter", self.timers["hunter_action_seconds"])
        else:
            self._after_resolution()

    def _after_resolution(self) -> None:
        """猎人反应已经结束，此时才能检查同时触发的胜负条件。"""
        living = [self.roles[p] for p in self.alive]
        wolves = living.count("werewolf")
        villagers = living.count("villager")
        good = len(living) - wolves
        if not wolves:
            self.winner = "好人胜利"
        elif (
            self.board["victory_policy"] == "parity"
            and wolves >= good
            or self.board["victory_policy"] == "edge"
            and (not villagers or good == villagers)
        ):
            self.winner = "狼人胜利"
        elif (
            self.after_day
            and self.day >= self.package.definition["rules"]["max_completed_days"]
        ):
            self.winner = "和局"
        if self.winner:
            self.enter("finished", 0)
            self.emit("result", self.winner)
        elif self.after_day:
            self.day += 1
            self._night()
        else:
            self._start_queue(self.alive, runoff=False)

    def _start_queue(self, speakers: list[str], runoff: bool) -> None:
        self.queue = speakers.copy()
        self._speaker(runoff)

    def _speaker(self, runoff: bool) -> None:
        if self.queue:
            policy = self.speech_policy["sequential"]
            self.speech = SpeechEngine(
                self.queue[:1], policy["max_total_chars_per_player"]
            )
            duration = (
                self.vote_policy["runoff_speech_timeout_per_candidate_seconds"]
                if runoff
                else policy["timeout_seconds"]
            )
            self.enter("runoff_speech" if runoff else "speech", duration)
            self.emit("system", "请" + self.seat(self.queue[0]) + "发言。")
        elif runoff:
            self._public_vote(True)
        else:
            policy = self.speech_policy["open_discussion"]
            self.speech = SpeechEngine(self.alive, policy["max_total_chars_per_player"])
            self.enter("open", policy["timeout_seconds"])
            self.emit("system", "自由补充开始，全员确认后可提前结束。")

    def _public_vote(self, runoff: bool) -> None:
        self.box = VotingEngine(
            self.alive, self.runoff if runoff else self.alive, "ABSTAIN", False
        )
        self.enter(
            "runoff" if runoff else "ballot", self.vote_policy["ballot_timeout_seconds"]
        )
        self.emit("system", "公开复投开始。" if runoff else "公开投票开始。")
        self.ballot_watermark = len(self.events)

    def _report_votes(self, audience: list[str] | None) -> str:
        labels = {"PASS": "空刀", "ABSTAIN": "弃权", "": "未投"}
        choices = {p: self.box.votes.get(p, "") for p in self.box.voters}
        details = "，".join(
            f"{self.seat(p)}→{labels.get(v, self.seat(v))}" for p, v in choices.items()
        )
        totals = Counter(v for v in choices.values() if v and v != "ABSTAIN")
        tally = "、".join(
            f"{labels.get(v, self.seat(v))} {n}票" for v, n in totals.items()
        )
        self.emit(
            "wolf_votes" if audience else "votes",
            details + "。计票：" + (tally or "无有效票"),
            audience,
            feed="channel" if audience else "votes",
            votes=choices,
            ballot=self.phase,
        )
        return tally or "无有效票"

    def _close_public_vote(self) -> None:
        tally = self._report_votes(None)
        abstained = sum(v == "ABSTAIN" for v in self.box.votes.values())
        missing = len(self.box.voters) - len(self.box.votes)
        detail = f"计票：{tally}。弃权{abstained}人，未投{missing}人。"
        top = self.box.leaders(count_pass=False)
        if self.phase == "ballot" and len(top) > 1:
            self.runoff = [p for p in self.alive if p in top]
            self.emit_round_result(
                f"第{self.day}轮放逐投票",
                "最高票平票，" + "、".join(map(self.seat, self.runoff)) + "进入复投。",
                detail,
            )
            self._start_queue(self.runoff, runoff=True)
            return
        target = top[0] if len(top) == 1 else ""
        self.emit_round_result(
            f"第{self.day}轮放逐{'复投' if self.phase == 'runoff' else '投票'}",
            self.seat(target) + "被放逐。" if target else "本日无人被放逐。",
            detail,
        )
        self._eliminate({target: {"vote"}} if target else {}, day_end=True)

    def legal(self, actor: str) -> Options:
        """每个工具和前端按钮共用这份白名单；PASS 与座位标识分离。"""
        if self.phase == "hunter":
            return (
                {"shoot": self.alive.copy(), "pass": [""]}
                if actor == self.reacting
                else {}
            )
        if actor not in self.alive:
            return {}
        role = self.roles[actor]
        if self.phase == "guard" and role == "guard":
            return {
                "guard": [p for p in self.night if p != self.last_guard],
                "pass": [""],
            }
        if self.phase == "seer" and role == "seer":
            return {"inspect": [p for p in self.night if p != actor], "pass": [""]}
        if self.phase == "witch" and role == "witch":
            actions: Options = {"pass": [""]}
            self_save = (
                self.day == 1 and self.board["witch_self_save"] == "first_night_only"
            )
            if self.antidote and self.attack and (actor != self.attack or self_save):
                actions["save"] = [self.attack]
            if self.poison:
                actions["poison"] = [p for p in self.night if p != actor]
            return actions
        if self.phase in {"wolf_discuss", "wolf_discuss_2"} and actor in self.wolves:
            if actor in self.speech.finished:
                return {"reopen": [""]}
            actions = {"finish": [""]}
            if self.speech.lengths[actor] < self.speech.limit:
                actions["channel"] = None
            return actions
        if self.phase in {"wolf_vote", "wolf_vote_2", "ballot", "runoff"}:
            choices = self.box.options(actor)
            return {"vote": choices} if choices else {}
        if (
            self.phase in {"speech", "runoff_speech", "open"}
            and actor in self.speech.speakers
        ):
            if actor in self.speech.finished:
                return {"reopen": [""]}
            actions = {"finish": [""]}
            if self.phase != "open" and not self.speech.lengths[actor]:
                actions["skip"] = [""]
            if self.speech.lengths[actor] < self.speech.limit:
                actions["speak"] = None
            return actions
        return {}

    def apply(self, actor: str, op: str, value: ActionValue) -> None:
        if not isinstance(value, str):
            raise RuleError("狼人杀行动需要单个值")
        # 狼队聊天里单独发送这条口令，与点击确认按钮走同一次状态变更。
        if op == "channel" and value == "发言完毕":
            op = "finish"
        if self.phase == "guard":
            self.guard = self.last_guard = value
            self._wolves()
        elif self.phase == "witch":
            if op == "save":
                self.saved, self.antidote = True, False
            elif op == "poison":
                self.toxin, self.poison = value, False
            self._seer()
        elif self.phase == "seer":
            if op == "inspect":
                faction = "狼人" if self.roles[value] == "werewolf" else "好人"
                self.emit(
                    "inspection", self.seat(value) + "的阵营是" + faction, [actor]
                )
            self._dawn()
        elif self.phase == "hunter":
            self.hunter_used = True
            if op == "shoot":
                self.alive.remove(value)
                self.emit("system", self.seat(actor) + "开枪带走" + self.seat(value))
                self.emit("eliminated", "你已出局。", [value])
            self._after_resolution()
        elif op == "vote":
            self.box.cast(actor, value)
            if self.box.complete:
                if self.phase in WOLF_PHASES:
                    self._close_wolf_vote()
                else:
                    self._close_public_vote()
        elif op in {"speak", "channel"}:
            self.speech.record(actor, value)
            self.emit(
                "faction" if op == "channel" else "speech",
                value,
                self.wolves if op == "channel" else None,
                feed="channel" if op == "channel" else "public",
                speaker=actor,
            )
        elif self.phase in {"open", "wolf_discuss", "wolf_discuss_2"}:
            if op == "reopen":
                self.speech.finished.remove(actor)
            else:
                self.speech.finished.add(actor)
            if self.phase != "open":
                message = "继续讨论" if op == "reopen" else "发言完毕"
                self.emit(
                    "faction",
                    f"{self.seat(actor)}{message}。",
                    self.wolves,
                    feed="channel",
                )
            if self.speech.finished == set(self.speech.speakers):
                if self.phase == "open":
                    self._public_vote(False)
                else:
                    self._start_wolf_vote()
        else:
            self.queue.pop(0)
            self._speaker(self.phase == "runoff_speech")

    def on_timeout(self) -> None:
        if self.phase in {"guard", "witch", "seer", "hunter"}:
            self.apply("", "pass", "")
        elif self.phase in {"wolf_discuss", "wolf_discuss_2"}:
            self._start_wolf_vote()
        elif self.phase in WOLF_PHASES:
            self._close_wolf_vote()
        elif self.phase in {"ballot", "runoff"}:
            self._close_public_vote()
        elif self.phase == "open":
            self._public_vote(False)
        else:
            self.queue.pop(0)
            self._speaker(self.phase == "runoff_speech")

    def request(self, actor: str) -> Data | None:
        """仅给收到请求的人提供专属操作及其弹窗标题。"""
        req = super().request(actor)
        if req:
            req["labels"] = {
                op: SKILL_LABELS[op] for op in req["options"] if op in SKILL_LABELS
            }
            if self.phase in PRIVATE_PHASE_LABELS:
                req["dialog_title"] = PRIVATE_PHASE_LABELS[self.phase]
        return req

    def agent_view(self, actor: str) -> Data:
        view = self.view(actor)
        if self.phase in {"ballot", "runoff", "wolf_vote", "wolf_vote_2"}:
            view["events"] = [
                e.data
                for e in self.events[: self.ballot_watermark]
                if e.audience is None or actor in e.audience
            ]
        return view

    def view(self, actor: str | None) -> Data:
        """从公开字段起步，再追加本人权限；夜间阶段、倒计时及票数均不公开。"""
        label = PUBLIC_LABELS.get(self.phase, "夜晚")
        if self.phase == "hunter":
            label = "放逐结算" if self.after_day else "天亮"
        view: Data = {
            "session": self.id,
            "board": self.board_id,
            "version": self.package.manifest["version"],
            **self.round_fields(),
            "phase": label,
            "alive": self.alive.copy(),
            "winner": self.winner,
            "events": self.history(actor),
            "request": None,
            "paused": self.paused_at is not None,
        }
        if self.phase in PUBLIC_LABELS and not self.winner:
            view["deadline"] = self.epoch_offset + self.deadline
            if self.phase in {"speech", "runoff_speech"}:
                view["speaker"] = self.queue[0]
                # 只发布本轮公开发言的完整座次，已跳过和超时的座位仍有位置。
                order = self.runoff if self.phase == "runoff_speech" else self.alive
                view["speech_order"] = order.copy()
            if self.phase == "open":
                view["finished_count"] = len(self.speech.finished)
                view["speaker_count"] = len(self.speech.speakers)
        if self.winner:
            view["reveal"] = self.roles.copy()
        if actor in self.roles and actor is not None:
            role = self.roles[actor]
            view.update(role=role, request=self.request(actor))
            if role == "werewolf":
                view["team_label"] = "狼队"
                view["channel_history_label"] = "已授权的狼队记录"
                view["team"] = [p for p in self.seats if self.roles[p] == "werewolf"]
                if actor in self.wolves and self.phase in WOLF_PHASES:
                    view["meeting"] = self.phase
                    view["meeting_title"] = PRIVATE_PHASE_LABELS[self.phase]
                    if self.phase in {"wolf_discuss", "wolf_discuss_2"}:
                        # 仅向参与本轮会议的存活狼人显示待确认座位。
                        view["pending_wolf_speakers"] = [
                            p for p in self.wolves if p not in self.speech.finished
                        ]
                        view["pending_speakers"] = view["pending_wolf_speakers"]
                        view["finish_hint"] = "全员发言完毕后立即投票。"
                    if self.paused_at is None:
                        view["deadline"] = self.epoch_offset + self.deadline
            if role == "witch":
                view["potions"] = {"antidote": self.antidote, "poison": self.poison}
                view["role_details"] = [
                    f"解药 {int(self.antidote)} · 毒药 {int(self.poison)}"
                ]
            if self.phase in {"ballot", "runoff"}:
                view["choice_labels"] = {"ABSTAIN": "弃权"}
            elif self.phase in {"wolf_vote", "wolf_vote_2"} and actor in self.wolves:
                view["choice_labels"] = {"PASS": "空刀"}
            if (
                self.phase in {"ballot", "runoff", "wolf_vote", "wolf_vote_2"}
                and actor in self.box.votes
            ):
                view["own_vote"] = self.box.votes[actor]
        if self.paused_at is not None and (
            "deadline" in view or "meeting" in view or (actor and self.legal(actor))
        ):
            view["remaining"] = max(0, self.deadline - self.paused_at)
            view.pop("deadline", None)
        return view
