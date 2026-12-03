"""阿瓦隆契约回归：使用统一行动入口、可控时钟和确定的洗牌，覆盖隐私与结算。"""

import asyncio
import json
import random
from collections import Counter
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.agents import AgentRuntime
from app.avalon import AvalonAdapter
from app.config import ServerSettings
from app.engine import RuleError
from app.registry import REGISTRY
from app.rooms import Command, Platform


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


def match(board="av_7_basic"):
    package = REGISTRY["avalon"].package
    n = package.definition["boards"][board]["player_count"]
    return AvalonAdapter(
        package, board, [f"p{i}" for i in range(n)], random.Random(11), Clock()
    )


def act(game, actor, op, value="", *, nonce=None):
    game.dispatch(actor, game.id, game.ticket, nonce or uuid4().hex, op, value)


def expire(game):
    game.clock.now = game.deadline
    game.tick()


def select_phase(game):
    """经正常发言、结束确认入口抵达当前任务的组队阶段。"""
    if game.phase == "role_ack":
        for p in game.seats:
            act(game, p, "ack_role")
    if game.phase == "speech":
        for p in game.seats:
            assert game.view(None)["speaker"] == p
            act(game, p, "skip")
    assert game.phase == "open"
    for p in game.seats:
        act(game, p, "finish")
    assert game.phase == "select"


def quest(game, fail_cards=0):
    select_phase(game)
    members = (game.evil + [p for p in game.seats if p not in game.evil])[
        : game.team_size
    ]
    act(game, game.leader, "propose_team", members)
    for p in game.seats:
        act(game, p, "vote", "APPROVE")
    for i, p in enumerate(members):
        act(game, p, "quest_card", "FAIL" if i < fail_cards else "SUCCESS")


@pytest.mark.parametrize("board", REGISTRY["avalon"].package.definition["boards"])
def test_deal_and_private_knowledge(board):
    game = match(board)
    assert Counter(game.roles.values()) == game.board["role_counts"]
    assert not {"role", "team", "reveal", "alive"} & game.view(None).keys()
    for p, r in game.roles.items():
        view = game.view(p)
        assert view["role"] == r and "meeting" not in view
        if r == "merlin":
            expected = [s for s in game.evil if game.roles[s] != "mordred"]
        elif r == "percival":
            expected = [s for s in game.seats if game.roles[s] in {"merlin", "morgana"}]
        elif p in game.evil and r != "oberon":
            expected = [s for s in game.evil if p != s and game.roles[s] != "oberon"]
        else:
            expected = []
        assert view.get("team", []) == expected
    with pytest.raises(RuleError):
        AvalonAdapter(game.package, board, game.seats[:-1])


def test_team_validation_pause_tie_and_five_rejections():
    game = match("av_6")
    select_phase(game)
    leader = game.leader
    a, b = [p for p in game.seats if p != leader][:2]
    for actor, members in [
        (a, [a, b]),
        (leader, [a]),
        (leader, [a, a]),
        (leader, [a, "alien"]),
    ]:
        with pytest.raises(RuleError):
            act(game, actor, "propose_team", members)
    act(game, leader, "propose_team", [a, b])
    ticket = game.ticket
    for p in game.seats[:3]:
        act(game, p, "vote", "APPROVE")
    assert game.view(None)["mission"]["submitted"] == 3
    assert "votes" not in game.view(None)["mission"]["proposals"][-1]
    assert "submitted" not in game.agent_view(b)["mission"]
    assert game.view(game.seats[0])["own_vote"] == "APPROVE"
    game.pause()
    game.clock.now += 500
    game.resume()
    with pytest.raises(RuleError):
        game.dispatch(b, game.id, ticket, "old", "vote", "REJECT")
    expire(game)
    record = game.view(None)["mission"]["proposals"][-1]
    assert record["timed_out"] == game.seats[3:] and not record["approved"]
    assert (game.round_index, game.proposal, game.rejections, game.phase) == (
        1,
        2,
        1,
        "open",
    )
    assert game.leader == game.seats[(game.seats.index(leader) + 1) % 6]
    for _ in range(4):
        select_phase(game)
        expire(game)
        assert len(set(game.team)) == game.team_size and game.proposals[-1]["automatic"]
        expire(game)
    assert game.winner == "反方胜利" and not game.quests


def test_fifth_proposal_can_pass_and_cards_are_anonymous():
    game = match("av_5")
    for _ in range(4):
        select_phase(game)
        expire(game)
        expire(game)
    select_phase(game)
    good = next(p for p in game.seats if p not in game.evil)
    evil = game.evil[0]
    act(game, game.leader, "propose_team", [evil, good])
    for p in game.seats:
        act(game, p, "vote", "APPROVE")
    assert game.phase == "cards" and game.rejections == 0
    assert game.legal(good) == {"quest_card": ["SUCCESS"]}
    with pytest.raises(RuleError):
        act(game, good, "quest_card", "FAIL")
    observer = next(p for p in game.seats if p not in game.team)
    with pytest.raises(RuleError):
        act(game, observer, "quest_card", "SUCCESS")
    before = game.view(observer)
    ticket = game.ticket
    act(game, evil, "quest_card", "FAIL", nonce="card")
    assert game.view(observer) == before
    assert game.view(evil)["own_vote"] == "FAIL"
    expire(game)
    game.dispatch(evil, game.id, ticket, "card", "quest_card", "FAIL")
    assert game.round_index == 2 and game.proposal == 1 and len(game.quests) == 1
    result = game.view(observer)["mission"]["history"][0]
    assert result == {
        "round": 1,
        "team": game.quests[0]["team"],
        "success": False,
        "success_cards": 1,
        "fail_cards": 1,
    }
    assert all("超时默认" not in e["text"] for e in game.history(observer))


@pytest.mark.parametrize(
    "board,fail_cards,succeeds",
    [
        ("av_6", 1, False),
        ("av_7", 1, True),
        ("av_10", 2, False),
    ],
)
def test_fourth_quest_threshold_and_fifth_single_failure(board, fail_cards, succeeds):
    game = match(board)
    for n in (0, 1, 0, fail_cards):
        quest(game, n)
    assert game.quests[3]["success"] is succeeds
    if not succeeds:
        quest(game, 1)
        assert game.winner == "反方胜利" and game.round_index == 5
    else:
        assert game.phase == "final_discuss" and not game.winner


@pytest.mark.parametrize(
    "choice,winner",
    [("merlin", "反方胜利"), ("percival", "正方胜利"), (None, "正方胜利")],
)
def test_final_channel_assassination_and_privacy(choice, winner):
    game = match("av_10")
    for _ in range(3):
        quest(game)
    roles = {role: p for p, role in game.roles.items()}
    assert not game.winner and game.phase == "final_discuss"
    for p in game.evil:
        assert game.view(p)["team"] == game.evil
    act(game, roles["oberon"], "channel", "只限终局反方讨论")
    good = roles["merlin"]
    assert "meeting" not in game.view(good) and not game.legal(good)
    act(game, game.evil[0], "finish")
    act(game, game.evil[0], "reopen")
    for p in game.evil:
        act(game, p, "finish")
    assert game.legal(roles["assassin"]) == {
        "assassinate": [p for p in game.seats if p not in game.evil]
    }
    assert not game.legal(roles["oberon"])
    if choice:
        act(game, roles["assassin"], "assassinate", roles[choice])
    else:
        expire(game)
    assert game.winner == winner and game.view(None)["reveal"] == game.roles
    assert all(e["feed"] not in {"channel", "private"} for e in game.history(None))
    assert not any(e["feed"] == "channel" for e in game.history(good))


@pytest.mark.asyncio
async def test_mixed_table_uses_the_shared_runtime():
    """真人走同一分发器，模型只从合法工具中选择，混合桌走完整刺杀流程。"""
    game = match()
    runtime = AgentRuntime(ServerSettings(llm_model=""))
    runtime.client = object()

    async def complete(messages, tools):
        by_name = {t["function"]["name"]: t["function"] for t in tools}
        name = next(
            op
            for op in ("finish", "propose_team", "vote", "quest_card", "assassinate")
            if op in by_name
        )
        schema = by_name[name]["parameters"]["properties"]["value"]
        value = (
            schema["items"]["enum"][: schema["minItems"]]
            if name == "propose_team"
            else schema["enum"][0]
        )
        return SimpleNamespace(
            tool_calls=[
                SimpleNamespace(
                    function=SimpleNamespace(
                        name=name, arguments=json.dumps({"value": value})
                    )
                )
            ]
        )

    runtime.complete = complete
    human = game.seats[0]
    for _ in range(150):
        if game.winner:
            break
        opts = game.legal(human)
        if opts and "reopen" not in opts:
            op = "finish" if "finish" in opts else next(iter(opts))
            options = opts[op]
            value = (
                options["candidates"][: options["count"]]
                if isinstance(options, dict)
                else options[0]
            )
            act(game, human, op, value)
        for p in game.seats[1:]:
            runtime.schedule(game, game.package, p, "稳健", game.dispatch)
        await asyncio.gather(*list(runtime.tasks.values()))
    assert game.winner and len(game.quests) == 3


def test_two_games_share_rooms_but_isolate_sessions_and_archives():
    """从房间正常入口建两桌，转让房主后保留队长，重开后旧行动失效。"""
    platform = Platform(ServerSettings(llm_model=""))

    def command(person, op, **kwargs):
        payload = {"room": person.room, "nonce": uuid4().hex, **kwargs}
        platform.handle(person, Command(op=op, **payload))

    def table(game_id, board, count):
        users = [platform.login("")[1] for _ in range(count)]
        command(users[0], "create", game=game_id, board=board, value="房主")
        for i, person in enumerate(users[1:], 1):
            command(person, "join", room=users[0].room, value=f"玩家{i}")
            command(person, "ready")
        command(users[0], "start")
        return platform.rooms[users[0].room], users

    avalon, players = table("avalon", "av_5", 5)
    wolves, others = table("werewolf", "ww_6", 6)
    game = avalon.game
    clock = Clock()
    clock.now = game.clock()
    game.clock = clock
    initial = game.leader
    command(players[0], "transfer", value=players[1].id)
    assert avalon.host == players[1].id and game.leader == initial
    wolf_view = platform.snapshot(others[0])["room"]["game"]
    assert "mission" not in wolf_view
    with pytest.raises(RuleError):
        command(
            players[0],
            "action",
            room=wolves.id,
            session=wolves.game.id,
            ticket=wolves.game.ticket,
            action="ack_role",
        )
    with pytest.raises(RuleError):
        command(
            players[0],
            "action",
            session=wolves.game.id,
            ticket=game.ticket,
            action="ack_role",
        )
    for _ in range(5):
        select_phase(game)
        expire(game)
        expire(game)
    command(players[1], "again", session=game.id)
    for person in players:
        if person.id != avalon.host:
            command(person, "ready")
    command(players[1], "start")
    assert avalon.game.id != game.id and not avalon.game.proposals
    assert platform.snapshot(players[0])["room"]["archives"][0]["winner"] == "反方胜利"
    with pytest.raises(RuleError):
        command(
            players[0], "action", session=game.id, ticket=game.ticket, action="ack_role"
        )
    assert wolves.game.id == wolf_view["session"]
