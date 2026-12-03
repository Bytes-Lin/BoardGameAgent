"""共享平台边界：匿名重连、房主转让、档案隔离及 Mock 模型统一提交。"""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.config import ServerSettings
from app.engine import RuleError
from app.rooms import GAMES, Command, Platform


def command(platform, person, op, **fields):
    payload = {"op": op, "room": person.room, "nonce": uuid4().hex, **fields}
    platform.handle(person, Command(**payload))


def table():
    platform = Platform(ServerSettings(llm_model=""))
    tokens_and_users = [platform.login("") for _ in range(6)]
    host = tokens_and_users[0][1]
    command(platform, host, "create", value="房主", board="ww_6")
    for i, (_, user) in enumerate(tokens_and_users[1:]):
        command(platform, user, "join", room=host.room, value=f"玩家{i}")
        command(platform, user, "ready")
    command(platform, host, "start")
    return platform, tokens_and_users, platform.rooms[host.room]


def test_reconnect_transfer_and_seat_retention():
    platform, users, room = table()
    token, host = users[0]
    other = users[1][1]
    game = room.game
    assert game
    before = platform.snapshot(host)["room"]["game"]
    assert platform.login(token)[1] is host
    assert platform.snapshot(host)["room"]["game"] == before
    command(platform, host, "pause", session=game.id)
    command(platform, host, "leave", value=other.id)
    assert room.host == other.id
    assert room.members[host.id].departed and host.id in game.alive
    with pytest.raises(RuleError):
        command(platform, host, "resume", room=room.id, session=game.id)
    command(platform, other, "resume", session=game.id)
    assert game.paused_at is None


def test_next_game_resets_secrets_but_retains_social_history():
    platform, users, room = table()
    host = users[0][1]
    game = room.game
    assert game
    command(platform, host, "social", value="休息时聊")
    game.emit("private", "仅本人可读", [host.id])
    game.winner = "好人胜利"
    command(platform, host, "again", session=game.id)
    assert room.game is None and all(not m.ready for m in room.members.values())
    for _, user in users[1:]:
        archive = platform.snapshot(user)["room"]["archives"][0]
        assert all(e["text"] != "仅本人可读" for e in archive["events"])
        command(platform, user, "ready")
    command(platform, host, "start")
    assert room.game.id != game.id
    assert all(
        e["text"] not in {"仅本人可读", "休息时聊"} for e in room.game.history(host.id)
    )
    assert room.social[-1]["text"] == "休息时聊"


@pytest.mark.asyncio
async def test_generic_agent_only_gets_bound_view_and_submits_through_room():
    platform, users, room = table()
    game = room.game
    assert game
    actor = game.role_actor("guard")
    spy = AsyncMock()
    spy.return_value = SimpleNamespace(
        tool_calls=[
            SimpleNamespace(
                function=SimpleNamespace(
                    name="guard", arguments=json.dumps({"value": game.seat(actor)})
                )
            )
        ]
    )
    runtime = platform.runtime
    runtime.client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=spy))
    )
    command(platform, users[0][1], "social", value="EXCLUDED_SOCIAL_TEXT")
    runtime.schedule(game, GAMES["werewolf"], actor, "稳健", room.dispatch)
    await asyncio.gather(*runtime.tasks.values())
    sent = spy.call_args.kwargs
    prompt = json.loads(sent["messages"][1]["content"])
    assert prompt["state"]["role"] == "guard" and "reveal" not in prompt["state"]
    assert prompt["seats"][game.seat(actor)] == room.members[actor].name
    assert all(p not in json.dumps(sent) for p in game.seats)
    assert "EXCLUDED_SOCIAL_TEXT" not in json.dumps(prompt)
    assert game.guard == actor and game.phase == "wolf_discuss"
