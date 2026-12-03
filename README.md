# BoardGame 桌游平台

大厅支持狼人杀（6 至 12 人、7 个版型）和阿瓦隆（5 至 10 人、12 个基础及进阶版型），规则包版本均为 0.1.0。创建房间时选择游戏即可切换版型。阿瓦隆默认使用 7 人基础局，任务规模、表决和角色情报见[阿瓦隆规则](games/avalon/skills/references/rules.md)。

Vue 首页是游戏大厅。FastAPI 在单进程内管理匿名身份、房间、规则引擎、计时和模型任务。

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

访问 [游戏大厅](http://localhost:5173/)。[服务连接页](http://localhost:5173/status) 分别显示 REST 和 WebSocket 状态。可单独打开 [后端健康接口](http://localhost:8000/api/health)。Vite 将同源的 `/api`、`/ws` 转发到 FastAPI。局域网内可使用部署电脑的局域网 IP 和端口 5173，Windows 防火墙需允许该端口在专用网络上入站。

macOS/Linux 使用项目自己的 `backend/.venv`，在根目录执行 `sh scripts/start.sh`；另开终端进入 `frontend` 后执行 `npm run dev`。启动脚本保持前台运行，按 Ctrl+C 结束。

## 配置与同端口部署

默认参数可直接启动。需要覆盖时，将根目录的 `config.example.yaml` 复制为 `config.yaml`，或将 `.env.example` 复制为 `.env`。后端优先读取进程环境变量，其次读取 `.env` 和 YAML。后端端口变更后，相应调整 `BOARDGAME_BACKEND_URL`，并重启开发服务器。

在 Windows 项目根目录运行 `.\scripts\build.bat`，完成后启动或重启 `.\scripts\start.bat`。macOS/Linux 对应命令为 `sh scripts/build.sh` 和 `sh scripts/start.sh`。构建产物位于 `frontend/dist`，后端通过端口 8000 同时提供首页、资源、API 和 WebSocket。内存模式使用单 worker。当前阶段面向本机及可信局域网开发。

## 进入对局

1. 填写昵称、选择版型并创建房间。其他玩家在各自浏览器进入相同服务地址，从大厅加入。同一浏览器配置文件的多个标签页共享身份；在一台电脑上模拟多个真人请使用独立浏览器配置文件。
2. 房主可以配置主持模式或添加 AI。真人与 AI 的总席位须与版型相符，所有非房主真人点击准备后，由房主开局。全真人配系统主持无需模型密钥。
3. 开局后在右栏查看身份，在行动面板完成发言、投票和角色技能。左栏提供暂停、继续和房主转让。刷新或断网重连恢复本人获准的状态。重启后端会清空内存会话与对局。
4. 配置 AI 时在根目录的本地 `.env` 设置 `BOARDGAME_LLM_BASE_URL`、`BOARDGAME_LLM_MODEL`、`BOARDGAME_LLM_API_KEY` 并重启后端。供应商需要支持 OpenAI 兼容的异步聊天和工具调用。使用云模型时，它将收到相应 AI 有权读取的对局信息。闲聊与会话凭证不进入提示词。

## 平台与游戏的边界

- `backend/app/rooms.py` 管理房间和座位；`engine.py` 管理统一行动校验、计时、授权历史、发言和票箱；`agents.py` 为已注册游戏调度模型。模型只能通过当前合法工具提交动作。暂停使旧请求失效，模型超时由规则处理。
- `registry.py` 绑定受信任的游戏适配器和版本化知识包。`werewolf.py` 负责狼人杀的昼夜、技能和胜负。`avalon.py` 负责阿瓦隆的队长轮转、组队表决、匿名任务牌与终局刺杀。两款游戏均通过注册章节 ID 读取本局规则。
- 浏览器使用单条 WebSocket 接收按身份过滤的快照。公开投票在封票后展示，狼队票与查验记录按各自授权范围交付。主持的公开旁白只可基于已发布的事实，智能主持通过公开规则库回答规则问题。

## 静态检查与验收

前端在 `frontend` 下运行 `npm run typecheck`。后端在 `backend` 下运行 `.\.venv\Scripts\python.exe -m ruff check app`。规则回归样例位于 `backend/tests`，多浏览器用例位于 `frontend/tests`。本次交付仅做静态检查，启动、完整对局与真实模型联调待验收。

开发范围和阶段定义见 [项目说明](BoardGame-development/BoardGame-docs/README.md) 和 [开发计划](BoardGame-development/BoardGame-docs/requirements/15-delivery.md)。
