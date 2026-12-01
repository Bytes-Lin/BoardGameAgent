"""组装平台 API、实时通信和生产环境的 Vue 静态资源。"""

from pathlib import PurePosixPath

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import FRONTEND_DIST
from .system import router

app = FastAPI(
    title="BoardGame",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
    swagger_ui_oauth2_redirect_url=None,
)
app.include_router(router)

assets = FRONTEND_DIST / "assets"
if assets.is_dir():
    app.mount("/assets", StaticFiles(directory=assets), name="assets")


@app.get("/{route:path}", include_in_schema=False)
async def frontend(route: str, request: Request) -> FileResponse:
    """浏览器页面请求回退至 SPA，缺失的接口和资源保持 404。"""
    if route.split("/", 1)[0] in {"api", "ws", "assets"} or PurePosixPath(route).suffix:
        raise HTTPException(404)
    if "text/html" not in request.headers.get("accept", ""):
        raise HTTPException(404)
    index = FRONTEND_DIST / "index.html"
    if not index.is_file():
        raise HTTPException(404, "开发模式请访问 Vite 首页，或先构建前端并重启后端。")
    return FileResponse(index, headers={"Cache-Control": "no-cache"})
