"""狼人杀规则回归场景；固定时钟与随机源，不依赖浏览器、真实模型或网络。"""

import random
from collections import Counter
from uuid import uuid4

import pytest

from app.engine import RuleError
from app.registry import REGISTRY
from app.werewolf import WerewolfAdapter


class Clock:
    """显式推进单调时钟，覆盖截止、暂停与跨轮晚到的操作。"""

    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


def match(count=9):
    package = REGISTRY["werewolf"].package
    return WerewolfAdapter(
        package,
        f"ww_{count}",
        [f"p{i}" for i in range(count)],
        random.Random(42),
        Clock(),
    )


def act(game, actor, op, value="", nonce=None):
    game.dispatch(actor, game.id, game.ticket, nonce or uuid4().hex, op, value)


def expire(game):
    game.clock.now = game.deadline
    game.tick()


def wolf_ballot(game):
    if game.phase == "guard":
        act(game, game.role_actor("guard"), "pass")
    assert game.phase == "wolf_discuss"
    expire(game)
    assert game.phase == "wolf_vote"


@pytest.mark.parametrize("n", range(6, 13))
def test_board_deal_and_secret_views(n):
    game = match(n)
    assert Counter(game.roles.values()) == game.board["role_counts"]
    assert len(game.alive) == n
    assert game.view(None)["phase"] == "夜晚"
    for actor in game.seats:
        view = game.view(actor)
        assert view["role"] == game.roles[actor]
        assert "reveal" not in view
        assert ("team" in view) == (game.roles[actor] == "werewolf")
    with pytest.raises(RuleError):
        WerewolfAdapter(game.package, game.board_id, game.seats[:-1])


def test_wolf_second_round_is_private_independent_and_idempotent():
    game = match()
    wolf_ballot(game)
    a, b, c = game.wolves
    x, y = game.good[:2]
    original = game.ticket
    act(game, a, "vote", x, "same")
    act(game, a, "vote", x, "same")
    assert game.box.votes == {a: x}
    assert "own_vote" not in game.view(b)
    with pytest.raises(RuleError):
        act(game, b, "vote", a)
    act(game, b, "vote", x)
    act(game, c, "vote", y)
    assert game.phase == "wolf_discuss_2" and not game.box.votes
    assert all(e["kind"] != "wolf_votes" for e in game.history(x))
    expire(game)
    with pytest.raises(RuleError):
        game.dispatch(b, game.id, original, "late", "vote", x)
    for player, choice in zip(game.wolves, [y, y, x], strict=True):
        act(game, player, "vote", choice)
    assert game.attack == y


def test_wolves_can_finish_both_discussions_without_advancing_clock():
    """确认只缩短讨论；撤销确认、独立投票和第二轮结算仍走原规则。"""
    game = match(7)
    a, b = game.wolves
    target = game.good[0]
    assert game.legal(target) == {}
    act(game, a, "channel", "发言完毕")
    assert game.phase == "wolf_discuss" and game.legal(a) == {"reopen": [""]}
    assert game.view(b)["pending_wolf_speakers"] == [b]
    assert "pending_wolf_speakers" not in game.view(target)
    assert "pending_wolf_speakers" not in game.view(None)
    assert game.history(b)[-1]["text"] == game.seat(a) + "发言完毕。"
    assert all(e["kind"] != "faction" for e in game.history(target))
    act(game, a, "reopen")
    assert game.view(a)["pending_wolf_speakers"] == game.wolves
    act(game, b, "finish")
    act(game, a, "channel", "我建议再看一号。")
    act(game, a, "finish")
    assert game.phase == "wolf_vote" and not game.box.votes
    act(game, a, "vote", target)
    act(game, b, "vote", "PASS")
    assert game.phase == "wolf_discuss_2"
    for wolf in game.wolves:
        act(game, wolf, "finish")
    assert game.phase == "wolf_vote_2" and not game.box.votes
    for wolf in game.wolves:
        act(game, wolf, "vote", target)
    assert game.attack == target and game.view(target)["phase"] == "夜晚"


@pytest.mark.parametrize(
    "n,self_save",
    [(7, True), (8, True), (9, True), (10, False), (11, False), (12, False)],
)
def test_witch_self_save_and_night_snapshot(n, self_save):
    game = match(n)
    witch = game.role_actor("witch")
    wolf_ballot(game)
    for wolf in game.wolves:
        act(game, wolf, "vote", witch)
    assert ("save" in game.legal(witch)) == self_save
    seer = game.role_actor("seer")
    act(game, witch, "poison", seer)
    assert not game.poison
    act(game, seer, "inspect", game.wolves[0])
    assert seer not in game.alive
    assert any(e["kind"] == "inspection" for e in game.history(seer))
    assert not any(e["kind"] == "inspection" for e in game.history(None))


@pytest.mark.parametrize(
    "guard,save,poison,dead",
    [
        (False, False, False, True),
        (True, False, False, False),
        (False, True, False, False),
        (True, True, False, True),
        (True, False, True, True),
    ],
)
def test_night_effects_and_hunter_priority(guard, save, poison, dead):
    game = match(12)
    hunter = game.role_actor("hunter")
    game.attack = hunter
    game.guard = hunter if guard else ""
    game.saved = save
    game.toxin = hunter if poison else ""
    game._dawn()
    assert (hunter not in game.alive) == dead
    assert (game.phase == "hunter") == (dead and not poison)


def test_guard_pass_resets_consecutive_restriction():
    game = match(6)
    guard = game.role_actor("guard")
    act(game, guard, "guard", guard)
    game._night()
    assert guard not in game.legal(guard)["guard"]
    expire(game)
    game._night()
    assert guard in game.legal(guard)["guard"]


def test_private_deadlines_and_pause_invalidate_inflight_actions():
    game = match()
    wolf_ballot(game)
    old = game.ticket
    game.pause()
    remaining = game.view(game.wolves[0])["remaining"]
    game.clock.now += 200
    game.tick()
    assert "remaining" not in game.view(game.good[0])
    assert game.view(game.wolves[0])["remaining"] == remaining
    game.resume()
    with pytest.raises(RuleError):
        game.dispatch(game.wolves[0], game.id, old, "stale", "vote", "PASS")
    assert game.deadline - game.clock() == remaining


def test_wolf_timeout_uses_only_current_ballot():
    game = match()
    wolf_ballot(game)
    act(game, game.wolves[0], "vote", game.good[0])
    game.clock.now = game.wolf_end
    game.tick()
    assert game.attack == game.good[0]
    game = match()
    wolf_ballot(game)
    expire(game)
    game.clock.now = game.wolf_end
    game.tick()
    assert game.attack == ""


def test_speech_quota_finish_reopen_and_ballot():
    game = match(6)
    game._start_queue(game.alive, runoff=False)
    for p in game.seats:
        assert game.speech.speakers == [p]
        act(game, p, "speak", "甲" * 150)
        act(game, p, "finish")
    first = game.seats[0]
    act(game, first, "finish")
    with pytest.raises(RuleError):
        act(game, first, "speak", "尚未撤销")
    act(game, first, "reopen")
    for _ in range(3):
        act(game, first, "speak", "甲" * 150)
    with pytest.raises(RuleError):
        act(game, first, "speak", "超出累计额度")
    for p in game.seats:
        act(game, p, "finish")
    assert game.phase == "ballot"
    with pytest.raises(RuleError):
        act(game, first, "vote", first)


def test_public_tie_two_candidates_then_no_elimination():
    game = match(6)
    game._public_vote(False)
    a, b, *_ = game.seats
    for repeat in range(2):
        for p in game.seats:
            act(game, p, "vote", b if p == a else a if p == b else "ABSTAIN")
        if repeat == 0:
            assert game.queue == [a, b]
            act(game, a, "finish")
            act(game, b, "finish")
    assert game.alive == game.seats
    assert game.day == 2
    assert len([e for e in game.history(None) if e["kind"] == "votes"]) == 2


@pytest.mark.parametrize(
    "n,roles,expected",
    [
        (8, ["werewolf", "werewolf", "seer", "villager"], "狼人胜利"),
        (8, ["werewolf", "villager", "villager", "villager"], ""),
        (12, ["werewolf", "werewolf", "seer", "villager"], ""),
        (12, ["werewolf", "seer"], "狼人胜利"),
        (12, [], "好人胜利"),
    ],
)
def test_victory_policies(n, roles, expected):
    game = match(n)
    remaining = roles.copy()
    game.alive = []
    for p, role in game.roles.items():
        if role in remaining:
            game.alive.append(p)
            remaining.remove(role)
    game._after_resolution()
    assert game.winner == expected


def test_hunter_resolves_before_win_and_twentieth_day_draw():
    game = match()
    hunter = game.role_actor("hunter")
    last = game.wolves[0]
    game.alive = [hunter, last, game.role_actor("villager")]
    game._eliminate({hunter: {"vote"}}, day_end=True)
    assert not game.winner and game.phase == "hunter"
    act(game, hunter, "shoot", last)
    assert game.winner == "好人胜利"
    game = match()
    game.day = 20
    game._eliminate({}, day_end=True)
    assert game.winner == "和局"


@pytest.mark.parametrize("n", range(6, 13))
def test_complete_twenty_day_match_using_only_legal_requests(n):
    """从正式开局入口走满昼夜：全员放弃技能/弃权，恰在第20天白天结算。"""
    game = match(n)
    for _ in range(3000):
        if game.winner:
            break
        for actor in game.seats:
            req = game.request(actor)
            if req is None:
                continue
            options = req["options"]
            if "pass" in options:
                act(game, actor, "pass")
            elif "vote" in options:
                act(game, actor, "vote", options["vote"][-1])
            elif "finish" in options:
                act(game, actor, "finish")
            else:
                continue
            break
        else:
            expire(game)
    assert game.day == 20 and game.winner == "和局"
    assert len([e for e in game.history(None) if e["kind"] == "result"]) == 1
