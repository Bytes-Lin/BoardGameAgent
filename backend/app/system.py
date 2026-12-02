"""REST 路由与单 WebSocket 协议。每个连接只传输与其匿名身份对应的快照。"""

import asyncio
from contextlib import suppress
from typing import Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field, ValidationError

from .engine import Data, RuleError
from .registry import REGISTRY
from .rooms import Command, Identity, Platform

router = APIRouter()


class HealthStatus(BaseModel):
    service: Literal["BoardGame"] = "BoardGame"
    status: Literal["ok"] = "ok"


@router.get("/api/health", response_model=HealthStatus)
async def health() -> HealthStatus:
    """返回应用状态，局域网启动检查无需模型或外部服务。"""
    return HealthStatus()


@router.get("/api/games")
async def games() -> list[Data]:
    """只发布已注册包的公开元数据。"""
    return [entry.listing() for entry in REGISTRY.values()]


@router.get("/api/games/{game_id}/rules/{document}")
async def rules(game_id: str, document: str) -> Data:
    entry = REGISTRY.get(game_id)
    if not entry or document not in entry.package.manifest["documents"]:
        raise HTTPException(404)
    return {
        "version": entry.package.manifest["version"],
        "markdown": entry.package.read(document),
    }


class Auth(BaseModel):
    op: Literal["auth"]
    token: str = Field(default="", max_length=128)


async def snapshots(
    socket: WebSocket, platform: Platform, person: Identity, changed: asyncio.Event
) -> None:
    """合并待推送更新并比较授权视图，避免秘密行动给旁观者制造额外网络事件。"""
    previous: Data | None = None
    while True:
        await changed.wait()
        changed.clear()
        state = platform.snapshot(person)
        if state != previous:
            await asyncio.wait_for(
                socket.send_json({"type": "STATE", "data": state}), timeout=10
            )
            previous = state


@router.websocket("/ws")
async def realtime(socket: WebSocket) -> None:
    """凭证在首条消息中传递；每次命令都绑定本连接的身份。"""
    origin = socket.headers.get("origin", "")
    try:
        source = urlsplit(origin)
        valid_origin = (
            source.scheme in {"http", "https"}
            and bool(source.netloc)
            and source.netloc.lower() == socket.headers.get("host", "").lower()
        )
    except ValueError:
        valid_origin = False
    if not valid_origin:
        await socket.close(code=1008)
        return

    await socket.accept()
    await socket.send_json({"type": "CONNECTED"})
    platform: Platform = socket.app.state.platform
    try:
        auth = Auth.model_validate_json(
            await asyncio.wait_for(socket.receive_text(), timeout=10)
        )
        token, person = platform.login(auth.token)
    except (TimeoutError, ValidationError, RuleError):
        await socket.close(code=1008)
        return
    except WebSocketDisconnect:
        return
    changed = asyncio.Event()
    platform.listeners.add(changed)

    async def receive_commands() -> None:
        while True:
            raw = await socket.receive_text()
            try:
                cmd = Command.model_validate_json(raw)
                platform.handle(person, cmd)
            except (RuleError, ValidationError) as exc:
                message = str(exc) if isinstance(exc, RuleError) else "命令格式无效"
                await socket.send_json({"type": "ERROR", "message": message})
            finally:
                # 即使本次提交过期，时钟也可能已经推进，所有连接重新取授权视图。
                platform.notify()

    tasks: list[asyncio.Task[None]] = []
    try:
        await socket.send_json({"type": "AUTH", "token": token})
        platform.notify()
        tasks = [
            asyncio.create_task(receive_commands()),
            asyncio.create_task(snapshots(socket, platform, person, changed)),
        ]
        completed, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in completed:
            task.result()
    except WebSocketDisconnect:
        pass
    except TimeoutError:
        with suppress(WebSocketDisconnect, RuntimeError):
            await socket.close(code=1013)
    finally:
        platform.listeners.discard(changed)
        person.connections -= 1
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        platform.notify()
