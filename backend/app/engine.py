"""平台共享的行动分发、权限事件、投票、发言额度、阶段计时与适配器契约。"""

import time
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any, Literal, TypedDict
from uuid import uuid4

Data = dict[str, Any]


class SeatSelection(TypedDict):
    """由适配器声明当前行动允许选择的座位及必须选满的人数。"""

    kind: Literal["seats"]
    candidates: list[str]
    count: int


ActionValue = str | list[str]
Options = dict[str, list[str] | SeatSelection | None]


class RuleError(ValueError):
    """可安全返回给当前操作者的规则错误。"""


def require(condition: object, message: str) -> None:
    if not condition:
        raise RuleError(message)


@dataclass
class Event:
    data: Data
    audience: frozenset[str] | None


class VotingEngine:
    """每次投票使用独立票箱；只有本轮合法选民可以提交且不可改票。"""

    def __init__(
        self, voters: list[str], targets: list[str], skip: str | None, self_vote: bool
    ):
        self.voters = voters.copy()
        self.targets = targets.copy()
        self.skip = skip
        self.self_vote = self_vote
        self.votes: dict[str, str] = {}

    def options(self, actor: str) -> list[str]:
        if actor not in self.voters or actor in self.votes:
            return []
        options = [p for p in self.targets if self.self_vote or p != actor]
        if self.skip is not None:
            options.append(self.skip)
        return options

    def cast(self, actor: str, choice: str) -> None:
        require(choice in self.options(actor), "选票已提交或候选无效")
        self.votes[actor] = choice

    @property
    def complete(self) -> bool:
        return len(self.votes) == len(self.voters)

    def leaders(self, *, count_pass: bool) -> list[str]:
        counts = Counter(v for v in self.votes.values() if count_pass or v != self.skip)
        return [v for v in counts if counts[v] == max(counts.values())]


class SpeechEngine:
    """一个发言阶段的资格、确认集合与按人累计的字符数。"""

    def __init__(self, speakers: list[str], limit: int = 450):
        self.speakers = speakers.copy()
        self.finished: set[str] = set()
        self.lengths: Counter[str] = Counter()
        self.limit = limit

    def record(self, actor: str, content: str) -> None:
        require(actor in self.speakers and actor not in self.finished, "当前不可发言")
        require(0 < len(content) <= 150, "每条发言限 1–150 字")
        require(
            self.lengths[actor] + len(content) <= self.limit, "本阶段累计发言已达上限"
        )
        self.lengths[actor] += len(content)


class GameEngine:
    """同步提交是单进程事件循环中的原子操作；网络和模型在引擎外等待。"""

    def __init__(self, seats: list[str], clock: Callable[[], float] = time.monotonic):
        self.id = uuid4().hex
        self.seats = seats.copy()
        self.seat_names: dict[str, str] = {}
        self.clock = clock
        self.epoch_offset = time.time() - clock()
        self.phase = ""
        self.ticket = ""
        self.deadline = 0.0
        self.paused_at: float | None = None
        self.round_index = 1
        self.winner = ""
        self.events: list[Event] = []
        self.seen: dict[tuple[str, str], tuple[str, str, str | tuple[str, ...]]] = {}

    def round_fields(self) -> Data:
        """快照和事件使用同一轮次，适配器可附加本游戏的轮次字段。"""
        return {"round": self.round_index}

    def speech_progress(self) -> float:
        """供打字延时使用的公开进度（0–1），适配器可按游戏进程调整。"""
        return 0.0

    def enter(self, phase: str, seconds: float) -> None:
        self.phase = phase
        self.ticket = uuid4().hex
        self.deadline = self.clock() + seconds

    def emit(
        self, kind: str, text: str, audience: Iterable[str] | None = None, **fields: Any
    ) -> None:
        # 不暴露全局序号，避免私密消息造成公开序号空洞。
        # 受众决定谁能读，feed 仅决定已授权事件在客户端的展示位置。
        feed = fields.pop("feed", "public" if audience is None else "private")
        data = dict(
            id=uuid4().hex,
            **self.round_fields(),
            kind=kind,
            text=text,
            feed=feed,
            **fields,
        )
        self.events.append(
            Event(data, None if audience is None else frozenset(audience))
        )

    def emit_round_result(self, title: str, text: str, detail: str) -> None:
        """在切换轮次前将公开结算写入历史，同时供客户端播报。"""
        self.emit(
            "system", text, closed=True, round_result={"title": title, "detail": detail}
        )

    def history(self, actor: str | None) -> list[Data]:
        return [
            e.data for e in self.events if e.audience is None or actor in e.audience
        ]

    def pause(self) -> None:
        self.tick()
        require(not self.winner and self.paused_at is None, "无法暂停")
        self.paused_at = self.clock()
        self.ticket = uuid4().hex

    def resume(self) -> None:
        start = self.paused_at
        require(start is not None, "对局未暂停")
        assert start is not None
        self.shift_deadlines(self.clock() - start)
        self.paused_at = None
        self.ticket = uuid4().hex

    def shift_deadlines(self, delta: float) -> None:
        self.deadline += delta

    def tick(self) -> None:
        if not self.winner and self.paused_at is None and self.clock() >= self.deadline:
            self.on_timeout()

    def request(self, actor: str) -> Data | None:
        options = self.legal(actor)
        if not options or self.paused_at is not None or self.winner:
            return None
        return {
            "session": self.id,
            "ticket": self.ticket,
            "phase": self.phase,
            "options": options,
            "deadline": self.epoch_offset + self.deadline,
        }

    def dispatch(
        self,
        actor: str,
        session: str,
        ticket: str,
        nonce: str,
        op: str,
        value: ActionValue,
    ) -> None:
        """真人与 AI 共用提交入口。先处理到期事件，再核验资格、目标与幂等键。"""
        require(session == self.id and actor in self.seats, "对局已变更")
        require(0 < len(nonce) <= 80, "请求标识无效")
        key = actor, nonce
        signature = ticket, op, tuple(value) if isinstance(value, list) else value
        if key in self.seen:
            require(self.seen[key] == signature, "重复请求内容不一致")
            return
        self.tick()
        require(
            not self.winner and self.paused_at is None and ticket == self.ticket,
            "行动已过期",
        )
        options = self.legal(actor)
        require(op in options, "没有此行动资格")
        targets = options[op]
        if isinstance(targets, dict):
            # 人数、重复和座位资格在落子前复核，真人与模型共用这个入口。
            require(
                isinstance(value, list)
                and len(value) == targets["count"]
                and all(
                    isinstance(seat, str)
                    and seat in targets["candidates"]
                    and seat in self.seats
                    for seat in value
                )
                and len(set(value)) == len(value),
                "请选择规定数量的不重复合法座位",
            )
        elif not isinstance(value, str):
            raise RuleError("此行动需要单个值")
        elif targets is None:
            value = value.strip()
            require(0 < len(value) <= 150, "每条发言限 1–150 字")
        else:
            require(value in targets, "目标无效")
        self.apply(actor, op, value)
        self.seen[key] = signature

    def legal(self, actor: str) -> Options:
        raise NotImplementedError

    def apply(self, actor: str, op: str, value: ActionValue) -> None:
        raise NotImplementedError

    def on_timeout(self) -> None:
        raise NotImplementedError

    def view(self, actor: str | None) -> Data:
        raise NotImplementedError

    def agent_view(self, actor: str) -> Data:
        """返回本人的决策快照。可冻结同时行动的输入，并用 record_queries 提供已授权的分轮查询表。"""
        return self.view(actor)
