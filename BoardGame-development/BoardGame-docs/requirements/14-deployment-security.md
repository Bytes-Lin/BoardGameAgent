# 14 工程结构、部署与安全

> 需求基线 v1.1（拆分整理） · 原总文档章节 2.3、14、15 · 实施阶段 P0 / 全阶段
> 本模块关联验收：T01、T04、T08、T16、T20、T22、T30（详见 [15 开发与验收](15-delivery.md)）。

[返回项目说明与文档导航](../README.md)

## 模块边界

FastAPI 应用生命周期、静态文件、启动脚本、配置、依赖、安全与资源边界。

## 需求规格

### 部署要求

- 单仓库，前后端开发分离；开发环境由 Vite 代理 `/api` 和 `/ws` 至 FastAPI。
- 生产环境编译前端静态文件，FastAPI 同端口提供 SPA、REST API、WebSocket 和头像资源；SPA 路由回退不得覆盖 API 或 WebSocket 路由。
- 默认监听 `0.0.0.0:8000`（可配置），Uvicorn 单 worker；禁止在内存状态模式下使用多 worker 分摊房间。
- 提供 Windows 启动脚本与 macOS/Linux 启动脚本、`.env.example`、`config.example.yaml` 和 README；脚本从项目根目录正确定位文件。
- 使用 Python 虚拟环境、`requirements.txt` / `requirements-dev.txt` 及 `package-lock.json` 固化经过测试的依赖；发布时可附预构建前端，运行服务不必再安装 Node.js。
- 首次安装及云模型调用可能需要互联网；局域网部署不等于完全离线。无 LLM 配置时，全真人 + Level 0 主持仍应可运行。
- 公网部署使用 HTTPS/WSS（可通过反向代理实现），配置 Origin 检查、连接及请求限流、资源上限。公网环境的滥用治理需进一步验证。

### 项目目录与模块组织

采用模块化单体架构。目录命名仅为建议，实际实现应结合现有仓库调整，不必为每个小职责建立空文件或独立类。

```text
BoardGame/
  README.md
  BoardGame-dependencies.md
  docs/                        # 本需求文档包（可放置于仓库 docs/）
  config.example.yaml
  .env.example
  .gitignore
  frontend/
    package.json
    package-lock.json
    vite.config.ts
    src/
      views/                   # LobbyView / RoomView
      components/
        lobby/
        room/
        profile/
        chat/                  # 共用 ChatPanel、GameChat、SocialChat
        game/                  # 身份卡、阶段、投票、任务、技能、结算
        dialogs/               # 阵营讨论与投票、房主转让、AI 配置
      stores/                  # session / lobby / room / game / chat / theme
      services/                # REST、WebSocketManager
      protocols/               # TS 类型与 Zod 校验
      composables/
      styles/
      router/
    tests/
  backend/
    requirements.txt
    requirements-dev.txt
    app/
      main.py                  # FastAPI 生命周期、API 与静态文件
      config/
      sessions/
      lobby/
      rooms/
      chat/
      websocket/
      protocols/
      events/
      engine/
        contracts/             # ActionRequest、Action、StateView 等
        mechanisms/            # speech / voting / phase / timer / roles ...
        adapters/
      game_master/             # Controller / System GM / NarrationService
      agents/
        runtime/               # Runtime / Scheduler / LLMClient
        player/
        game_master/
        prompts/
        context/
        memory/                # SummaryService / MemoryExtractor
        tools/
        skills/
      game_registry/           # Loader / Validator / 注册接口
      game_modules/            # 受信任的内置游戏规则实现
    tests/
  games/                       # 游戏定义、Markdown 知识和资源
    werewolf/
    avalon/
    witch_town/
  scripts/
    start.bat
    start.sh
    build.bat
    build.sh
```

前端使用可复用组件；公共协议与运行时校验保持同步。模块之间通过类型化接口和事件交互，禁止前端直接调用模型、Agent 绕过引擎写状态、游戏模块依赖 Vue 组件内部细节。

### 非功能需求与安全边界

| 项目 | 实现要求 |
|---|---|
| 可靠性 | 模型不可用、个别客户端断线、请求重复不得破坏游戏状态；必要流程可用固定逻辑运行 |
| 并发 | 单房间状态串行提交，跨房间可并发；模型调用使用异步 IO 和并发限额 |
| 实时性 | 聊天、状态和事件及时推送；慢客户端与模型等待不阻塞其他玩家 |
| 公平性 | 客户端仅获得授权视图，身份、秘密票、阵营记录不得发送给无权玩家或其他模型上下文 |
| 数据校验 | Pydantic/Zod、服务端权限检查、合法目标和阶段校验；消息体、头像、规则资源设置上限 |
| 安全 | 防 XSS、目录穿越、恶意文件、消息泛滥、会话伪造、越权访问、提示注入和任意工具执行 |
| 资源管理 | 限制房间/成员/消息/上传/模型任务数量、历史保留和日志体积；清理已关闭房间及任务 |
| 可观测性 | 关联 room_id、game_session_id、action_request_id、agent_id，记录关键事件、模型请求结果、耗时、错误及 Token 用量；默认不记录密钥及完整敏感 Prompt |
| 可维护性 | 类型化接口、独立规则测试、文档与规则版本绑定，避免重复代码与过早泛化 |
| 可访问性 | 日夜主题均保持可读对比度；状态不能只依赖颜色；键盘输入与弹窗操作清晰 |

本平台只能约束系统内的权限和交互，无法阻止真人使用外部渠道交流秘密。首版不承诺大规模公网负载或跨服务重启恢复；需要后续实际压测和扩展设计。

## 实现补充与边界检查

以下是为 Codex 明确实现边界而整理的接口、边界条件与建议，未决参数仍以 [15 开发与验收](15-delivery.md) 为准。

- 使用已经安装的 pip/npm 依赖；先检查现有项目，不重复初始化或覆盖锁文件。真实 API 密钥仅服务端读取，禁止提交或打包。
- 前后端开发模式 Vite 代理 `/api` 与 `/ws`；生产模式使用同端口静态 SPA、API、WS，确保 SPA fallback 不吞掉 API/WS 路由。
- 单 worker 内存模式是首版约束；重启丢失对局是已知边界。部署脚本必须从自身路径定位工程；绑定局域网可访问地址，并说明防火墙与公网 HTTPS/WSS。
- 公网环境需要 Origin 校验、请求与连接限流、上传限制和滥用治理；不能声称首版已达到生产级安全或防作弊。对模型与日志的授权范围同样检查。
- 目录与类名是建议，不强制生成空模块；测试和文档应跟随实际实现。

## 设计参考图

以下图片为根据对话方案重新绘制的静态参考，并非已实现的应用界面；示例人名、角色、票数与布局均不构成正式规则。

![开发与生产部署｜单 FastAPI 进程](../diagrams/deployment-flow.png)

