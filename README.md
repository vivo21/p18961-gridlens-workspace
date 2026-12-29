# GridLens 光伏运维告警台 · 性能优化题

【18961 B5 性能优化 · FastAPI + React · 专家】做题者初始 workspace

本仓库是题目的初始工作区：`backend/` 是 Naive 的 FastAPI + SQLAlchemy + SQLite 实现，`frontend/` 是配套的 React 18 + TypeScript + Vite 告警台页面。
完整要求、接口契约、性能预算与前端交互契约见 [TASK.md](TASK.md)。评分由外部独立判分器按 TASK.md 执行，本仓库不包含判分器源码、参考解或评分证据。

## 快速开始

需要 Python 3.10+、Node.js 20+ 与 pnpm 11。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

Set-Location frontend
pnpm install --frozen-lockfile
pnpm run build
pnpm test
Set-Location ..

# 启动后端（已构建前端时同源提供页面；演示库为空库时自动填充）
$env:GRIDLENS_AUTOSEED = "1"
.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --app-dir backend --host 127.0.0.1 --port 8000
```

打开 `http://127.0.0.1:8000/`。演示库 `data/gridlens_demo.sqlite3` 已包含 16 个站点、96 台设备、69,120 条小时级读数与 1,200 条告警；
`scripts/seed_demo.py --reset` 可用固定种子 18961 重新生成。数据库路径可用环境变量 `GRIDLENS_DB` 指定。

## 可见自测

- 前端冒烟测试：`cd frontend && pnpm install --frozen-lockfile && pnpm test`（只验证页面能渲染标题与空列表）。
- 后端可启动后用浏览器或自己的脚本验证 TASK.md 的接口契约与性能预算；判分器不在本仓库中。
- 验收口径（51 条后端检查、12 条前端组件检查、7 条真实浏览器 E2E 检查，共 70 项，以及预算 B1–B4）以 TASK.md 与外部判分为准。

## 允许修改范围

- `backend/app/` 下的实现与 `INDEX_STATEMENTS` 索引定义、`frontend/src/` 下的实现。
- 保持 `create_app(db_path=None)` 工厂签名、`GET /api/health`、所有接口路径与响应语义、表名列名、前端可访问名称与中文文案。
- 不新增运行时依赖，不修改 `frontend/package.json` 的依赖与锁文件，不写死判分数据。

## 来源与授权

全部业务代码、题面与合成数据为本题原创，采用 MIT License（见 `LICENSE`）；第三方依赖许可证见 `THIRD_PARTY_NOTICES.md`，
来源与合成数据声明见 `SOURCES.md`。
