"""项目启动入口；单 worker 保证后续房间和会话共享同一份内存状态。"""

import uvicorn

from .config import ServerSettings

if __name__ == "__main__":
    settings = ServerSettings()
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        workers=1,
        ws_max_size=65536,
    )
