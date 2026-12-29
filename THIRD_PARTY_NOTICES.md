# THIRD PARTY NOTICES

本题包的业务代码与文档为原创（MIT，见 `LICENSE`）。仓库不复制第三方源码，但运行与判分依赖以下开源包；
它们由 `backend/requirements.txt`、`frontend/package.json` 与
`frontend/pnpm-lock.yaml` 锁定版本，从各自官方注册表安装。以下列出直接依赖及其上游许可证（SPDX 标识）。

## Python 运行时

| 包 | 锁定版本 | 许可证 | 用途 |
|---|---|---|---|
| FastAPI | 0.115.14 | MIT | HTTP API 框架 |
| Starlette | 0.46.2（FastAPI 传递依赖） | BSD-3-Clause | ASGI 工具集 |
| Uvicorn | 0.35.0 | BSD-3-Clause | ASGI 服务器 |
| SQLAlchemy | 2.0.41 | MIT | ORM / SQL Core |
| Pydantic | 2.11.7 | MIT | 请求校验（FastAPI 依赖） |
| pydantic-core | 2.33.2（传递依赖） | MIT | Pydantic 核心 |

## 前端运行时与开发依赖

| 包 | 锁定版本 | 许可证 | 用途 |
|---|---|---|---|
| React | 18.3.1 | MIT | UI 运行时 |
| React DOM | 18.3.1 | MIT | DOM 渲染 |
| Vite | 5.4.14 | MIT | 构建与开发服务器 |
| @vitejs/plugin-react | 4.3.4 | MIT | React 插件 |
| TypeScript | 5.7.2 | Apache-2.0 | 类型检查 |
| Vitest | 2.1.9 | MIT | 前端组件测试 |
| jsdom | 25.0.1 | MIT | 组件测试 DOM 环境 |
| @testing-library/react | 16.1.0 | MIT | React 交互测试 |
| @types/react | 18.3.12 | MIT | 类型声明 |
| @types/react-dom | 18.3.1 | MIT | 类型声明 |

`frontend/pnpm-lock.yaml` 还锁定了上述包的传递依赖（包括 esbuild、rollup、vite 的转译插件等），
其许可证以上游发布物为准；安装 `node_modules` 后可用 `pnpm licenses list` 查看完整清单。
本仓库不提交 `node_modules/`，也不需要从本仓库再分发这些依赖。

## 浏览器

E2E 使用本机已安装的 Microsoft Edge 或 Chromium（通过 Playwright 的 `executable_path` 指定），
不随仓库分发浏览器二进制。Playwright 本身按其 Apache-2.0 许可证提供驱动能力。
