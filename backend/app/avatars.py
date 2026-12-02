"""头像上传限流、像素验证和统一重编码。资源随匿名会话保存在内存。"""

import asyncio
import hashlib
from io import BytesIO
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, Response
from PIL import Image, ImageOps, UnidentifiedImageError

from .rooms import Platform

router = APIRouter()


def normalise(raw: bytes) -> bytes:
    """先限制解码尺寸，再裁切重编码；不保留元数据或原始上传内容。"""
    try:
        with Image.open(BytesIO(raw), formats=("JPEG", "PNG", "WEBP")) as image:
            if image.width * image.height > 12_000_000:
                raise HTTPException(413, "图片尺寸过大")
            square = ImageOps.fit(
                ImageOps.exif_transpose(image).convert("RGB"), (256, 256)
            )
            output = BytesIO()
            square.save(output, format="JPEG", quality=85)
            return output.getvalue()
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        Image.DecompressionBombError,
    ) as exc:
        raise HTTPException(400, "头像图片无效") from exc


@router.post("/api/avatar")
async def upload(request: Request) -> dict[str, str]:
    platform: Platform = request.app.state.platform
    method, _, token = request.headers.get("authorization", "").partition(" ")
    identity = platform.tokens.get(hashlib.sha256(token.encode()).hexdigest())
    if method.lower() != "bearer" or not identity:
        raise HTTPException(401)
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > 2_000_000:
            raise HTTPException(413, "头像文件过大")
        raw.extend(chunk)
    identity.avatar_data = await asyncio.to_thread(normalise, bytes(raw))
    identity.avatar = f"/api/avatar/{identity.id}/{uuid4().hex}"
    platform.notify()
    return {"url": identity.avatar}


@router.get("/api/avatar/{player}/{revision}")
async def avatar(player: str, revision: str, request: Request) -> Response:
    identity = request.app.state.platform.people.get(player)
    if not identity or identity.avatar != f"/api/avatar/{player}/{revision}":
        raise HTTPException(404)
    return Response(
        identity.avatar_data,
        media_type="image/jpeg",
        headers={"Cache-Control": "private, max-age=86400"},
    )
