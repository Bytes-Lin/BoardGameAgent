# BoardGame 桌游平台

当前为 P0 基础框架。Vue 首页分别显示 FastAPI 健康检查和 WebSocket 握手状态，后端中断时页面会自动重连。房间、对局和 Agent 按后续开发阶段接入。

## 开发启动

使用 Python 3.12、Node.js 24.15.0 和项目已安装的依赖。在项目根目录打开两个 PowerShell 终端，分别运行以下命令。

**终端一 · 后端**

```powershell
.\scripts\start.bat
```

**终端二 · 前端**

```powershell
Set-Location frontend
npm.cmd run dev
```

访问 [开发首页](http://localhost:5173/)。两行均显示「已连接」表示 REST 和实时服务都已响应。可单独打开 [后端健康接口](http://localhost:8000/api/health)。Vite 将同源的 `/api`、`/ws` 转发到 FastAPI。局域网内可使用部署电脑的局域网 IP 和端口 5173，Windows 防火墙需允许该端口在专用网络上入站。

macOS/Linux 使用项目自己的 `backend/.venv`，在根目录执行 `sh scripts/start.sh`；另开终端进入 `frontend` 后执行 `npm run dev`。启动脚本保持前台运行，按 Ctrl+C 结束。

## 配置与同端口部署

默认参数可直接启动。需要覆盖时，将根目录的 `config.example.yaml` 复制为 `config.yaml`，或将 `.env.example` 复制为 `.env`。后端优先读取进程环境变量，其次读取 `.env` 和 YAML。后端端口变更后，相应调整 `BOARDGAME_BACKEND_URL`，并重启开发服务器。

在 Windows 项目根目录运行 `.\scripts\build.bat`，完成后启动或重启 `.\scripts\start.bat`。macOS/Linux 对应命令为 `sh scripts/build.sh` 和 `sh scripts/start.sh`。构建产物位于 `frontend/dist`，后端通过端口 8000 同时提供首页、资源、API 和 WebSocket。内存模式使用单 worker。当前阶段面向本机及可信局域网开发。

## 静态检查与验收

前端在 `frontend` 下运行 `npm run typecheck`。后端在 `backend` 下运行 `.\.venv\Scripts\python.exe -m ruff check app`。启动与浏览器联调由开发者手动验证。

开发范围和阶段定义见 [项目说明](BoardGame-development/BoardGame-docs/README.md) 和 [开发计划](BoardGame-development/BoardGame-docs/requirements/15-delivery.md)。
