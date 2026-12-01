"""提供公开的健康检查及单 WebSocket 连接握手。"""

from typing import Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, WebSocket
from pydantic import BaseModel

router = APIRouter()


class HealthStatus(BaseModel):
    service: Literal["BoardGame"] = "BoardGame"
    status: Literal["ok"] = "ok"


@router.get("/api/health", response_model=HealthStatus)
async def health() -> HealthStatus:
    """返回应用状态，局域网启动检查无需模型或外部服务。"""
    return HealthStatus()


@router.websocket("/ws")
async def realtime(socket: WebSocket) -> None:
    """校验浏览器来源后确认连接，业务消息将在对应模块中注册。"""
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
    # Uvicorn 管理协议层心跳。当前入口仅确认连接，拒绝未注册的业务命令。
    message = await socket.receive()
    if message["type"] == "websocket.receive":
        await socket.close(code=1003)
