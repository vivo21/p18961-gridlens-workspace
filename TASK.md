# GridLens 光伏运维告警台 · 性能优化题（FastAPI + React）

> 难度：专家　技术栈：FastAPI + SQLAlchemy + SQLite；React 18 + TypeScript + Vite
> 目标：在保持接口与交互语义不变的前提下，把告警台后端从 N+1 / 全表加载优化到固定语句数与分页取行，
> 把前端从逐行补查 / 无防抖 / 无用请求保护优化为单次批量交互。

## 1. 背景

`backend/` 是一个光伏电站运维后端，提供站点列表、单站看板（发电量按本地日聚合）、告警列表（筛选 / 排序 / 分页）、
告警详情、单条确认与批量确认接口。`frontend/` 是配套的告警台页面。

初始实现**功能基本可用但性能很差**，且批量确认在并发下会重复确认同一告警：

- `GET /api/sites` 对每个站点循环查询设备、逐设备查询最新读数、逐站点统计未确认告警；
- `GET /api/sites/{site_id}/dashboard` 逐设备把全部历史读数读入 Python 再聚合；
- `GET /api/alarms` 把全部告警读入 Python 后逐行补查设备与站点、在 Python 里过滤 / 排序 / 分页；
- `POST /api/alarms/ack` 对每个 id 逐条 `SELECT` + `UPDATE` 再补查设备与站点；
- 前端首屏对每条告警再请求一次详情；搜索每次按键都发请求；过期响应会覆盖新结果；确认时逐条调用单条确认并重拉列表。

你的任务是优化这些路径，使它们满足第 5 节的性能预算与第 6 节的交互契约，同时保持第 4 节的全部接口语义
（字段、排序、筛选、边界与错误码）。**判分器在独立 SQLite 数据库上运行，通过插桩统计真实执行的 SQL 语句数与取行数，
并对前端执行组件级交互测试与真实浏览器 E2E 测试。**

## 2. 初始代码与运行方式

```text
backend/app/
  main.py           create_app(db_path=None) 工厂；uvicorn 用 --factory 启动
  db.py             建表 DDL 与索引定义（INDEX_STATEMENTS）
  models.py         SQLAlchemy ORM 模型
  seed.py           确定性合成演示数据（固定种子 18961）
  timeutil.py       UTC 时间戳与固定偏移本地日换算
  routes_sites.py   站点列表 / 单站看板
  routes_alarms.py  告警列表 / 详情 / 单条确认 / 批量确认
frontend/
  src/              React + TypeScript 告警台（当前为基线实现）
  package.json      React 18.3.1、Vite 5.4.14、TypeScript 5.7.2、Vitest 2.1.9
data/gridlens_demo.sqlite3   预生成的演示库（16 站 × 6 设备 × 30 天小时级读数 + 1200 条告警）
scripts/seed_demo.py         重新生成演示库
```

环境要求：Python 3.10+；Node.js 20+ 与 pnpm 11。后端依赖见 `backend/requirements.txt`，前端依赖已锁定在
`frontend/pnpm-lock.yaml`（`pnpm install --frozen-lockfile`）。不需要外部数据库或网络服务。

创建虚拟环境、安装依赖并启动：

```text
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
cd frontend && pnpm install --frozen-lockfile
cd .. && .venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --app-dir backend --host 127.0.0.1 --port 8000
```

判分在独立环境进行；做题者 workspace 只需要安装 `backend\requirements.txt` 即可运行应用。

构建前端后（`cd frontend && pnpm run build`，产物在 `frontend/dist`），后端会在同源 `/` 提供页面；
未构建时 API 仍可独立工作。数据库路径可用环境变量 `GRIDLENS_DB` 指定；`create_app(db_path)` 也接受显式路径。
`GRIDLENS_AUTOSEED=1` 会在空库中生成演示数据。判分器始终显式传入自己的临时数据库路径，并保持 `GRIDLENS_AUTOSEED=0`。

**允许修改**：`backend/app/` 下的实现、`frontend/src/` 下的实现、`db.py` 中的 `INDEX_STATEMENTS`（可新增索引）。
**必须保持**：`create_app(db_path=None)` 工厂签名、`GET /api/health`、所有接口路径与响应字段语义、表名与列名、
前端可访问名称与文案（第 6 节）。**不得新增**运行时依赖；
不得改变演示数据或种子公式来规避性能问题；不得把判分数据写死在代码里。

## 3. 数据模型

SQLite。`backend/app/db.py` 的 `SCHEMA_STATEMENTS` 是权威 DDL（表名、列名、CHECK 约束），判分库使用同一结构：

| 表 | 列 | 说明 |
|---|---|---|
| `sites` | `id` 主键、`name`、`region`、`tz_offset_minutes` | 站点；`tz_offset_minutes` 为固定 UTC 偏移（分钟，可为负、可含 30/60 分钟） |
| `devices` | `id` 主键、`site_id`、`serial` 唯一、`model`、`rated_kw` | 设备 |
| `readings` | `id` 主键、`device_id`、`ts`、`energy_wh`、`power_w` | 小时级读数；`ts` 为 UTC 字符串 |
| `alarms` | `id` 主键、`device_id`、`severity`、`code`、`message`、`status`、`opened_at`、`acked_at` | 告警 |

约定：

- 所有时间戳为 UTC 秒级 ISO-8601 字符串，形如 `2026-03-01T00:00:00Z`，字典序即时间序。
- `severity ∈ {critical, warning, info}`；`status ∈ {open, acked, resolved}`。
- **最新读数**：某设备满足 `(ts, id)` 最大的那条读数（先比 `ts`，相同再比 `id`）。
- **本地日**：把 UTC 时间戳加上站点 `tz_offset_minutes` 后取日期部分，格式 `YYYY-MM-DD`；不使用夏令时。
- 站点可能没有设备；设备可能没有读数；告警可能指向任意设备。

## 4. 接口契约

### 4.1 `GET /api/sites`

返回按 `id` 升序的数组，每项：

| 字段 | 含义 |
|---|---|
| `id`、`name`、`region` | 站点字段 |
| `device_count` | 该站点的设备数（无设备为 0） |
| `open_alarm_count` | 该站点所有设备下 `status = open` 的告警数 |
| `latest_power_w` | 该站点每个设备「最新读数」的 `power_w` 之和；设备无读数为 0，站点无读数为 0 |

### 4.2 `GET /api/sites/{site_id}/dashboard?days=7`

- `days` 默认 7，整数范围 1..31；越界或非整数返回 422。
- 站点不存在返回 404，响应体 `{"detail":"Site not found"}`。
- 响应：

```json
{
  "site": {"id": 1, "name": "...", "region": "...", "tz_offset_minutes": 480},
  "window": {"days": 7, "start_date": "2025-12-31", "end_date": "2026-01-06"},
  "daily": [{"date": "2026-01-01", "energy_wh": 300, "reading_count": 2}],
  "top_devices": [{"device_id": 2, "serial": "SN-0002", "energy_wh": 860}],
  "alarm_counts": {"open": 3, "acked": 2, "resolved": 2}
}
```

- **窗口锚定在数据上，不随系统时钟变化**：`end_date` 是该站点所有读数中最大的**本地日**；
  `start_date = end_date - (days - 1) 天`。站点没有任何读数时 `start_date` 与 `end_date` 均为 `null`。
- `daily`：窗口内每个有读数的本地日一条，按日期升序；`energy_wh` 为该本地日全站读数 `energy_wh` 之和，
  `reading_count` 为读数条数。没有读数的日期不出现。
- `top_devices`：窗口内有读数的设备按窗口内 `energy_wh` 总和降序，总和相同按 `device_id` 升序，最多 5 个；
  窗口内没有读数的设备不出现。窗口外的读数不参与任何计算。
- `alarm_counts`：该站点全部历史告警按状态计数（不受 `days` 窗口影响），缺失状态为 0。

### 4.3 `GET /api/alarms`

查询参数：

| 参数 | 规则 |
|---|---|
| `status` | 可选，`open` / `acked` / `resolved`；其他值 422 |
| `severity` | 可选，`critical` / `warning` / `info`；其他值 422 |
| `site_id` | 可选整数；过滤设备所属站点；不存在的站点返回空结果 |
| `q` | 可选字符串；对 `message` **或** 设备 `serial` 做子串匹配（见下） |
| `page` | 默认 1，整数 ≥ 1；0 或负数 422 |
| `page_size` | 默认 20，整数 1..100；越界 422 |

`q` 匹配规则：**ASCII 不区分大小写的字面子串匹配**。`%`、`_`、`\` 都只匹配它们自身，
不是通配符或转义符；`q` 为空字符串时等价于不传。匹配对象是告警 `message` 或设备 `serial`（任一命中即可）。

排序固定为 `opened_at DESC, id DESC`（同一时刻 id 大的在前）。

响应：

```json
{
  "items": [{
    "id": 10, "site_id": 2, "site_name": "赤沙光伏站",
    "device_id": 3, "device_serial": "SN-0003",
    "severity": "critical", "code": "E-110", "message": "...",
    "status": "acked", "opened_at": "2026-01-05T02:00:00Z", "acked_at": "2026-01-05T03:00:00Z"
  }],
  "page": 1, "page_size": 20, "total": 12,
  "total_pages": 1,
  "summary": {"open": 6, "acked": 3, "resolved": 3}
}
```

- `items`：当前页的告警，必须包含上述全部字段（`site_name` 与 `device_serial` 来自设备与站点查询；
  `acked_at` 未确认时为 `null`）。
- `total`：满足全部筛选条件的总条数（含 `status` 过滤）；`total_pages = ceil(total / page_size)`，`total` 为 0 时为 0。
  页码超出末页返回空 `items`，`total` 与 `total_pages` 不变。
- `summary`：按状态统计的条数，**忽略 `status` 过滤**，但遵守 `site_id`、`severity` 与 `q` 过滤；缺失状态为 0。

### 4.4 `GET /api/alarms/{alarm_id}`

返回与列表项相同结构的单条告警（含 `site_id`、`site_name`、`device_serial`）。不存在返回 404
`{"detail":"Alarm not found"}`。该接口必须保留。

### 4.5 `POST /api/alarms/{alarm_id}/ack`

- 仅 `status = open` 的告警可以确认：成功时把 `status` 置为 `acked`、`acked_at` 置为当前 UTC 时间
  （秒级 `YYYY-MM-DDTHH:MM:SSZ`），返回完整告警项（与 4.4 同结构）；重复确认或确认已解决返回 409
  `{"detail":"Alarm is not open"}`；不存在返回 404 `{"detail":"Alarm not found"}`。
- 该接口必须保留，语义不变。

### 4.6 `POST /api/alarms/ack`

请求体 `{"ids": [整数, ...]}`：`ids` 必填，长度 1..100，元素为整数；不满足返回 422。重复 id 按去重处理。

语义（在一个事务内完成，并发调用时同一条 `open` 告警只能被其中一个调用确认成功）：

- 对每个去重后的 id：
  - 不存在 → 记入 `not_found_ids`；
  - 存在且 `status = open` → 置为 `acked`，`acked_at` 取本次请求的同一 UTC 时间戳，并放入 `updated`；
  - 存在但已非 `open` → 不修改，记入 `skipped_ids`。
- 响应：

```json
{
  "updated": [{"id": 1, "...": "完整告警项，结构同 4.3 的 items"}],
  "updated_count": 1,
  "skipped_ids": [3],
  "not_found_ids": [999]
}
```

- `updated` 按 `id` 升序，每项是确认后的完整告警项；`skipped_ids` 与 `not_found_ids` 各自升序去重。
- 重复提交同一批 id 是幂等的：第二次调用 `updated` 为空，原本可确认的 id 全部进入 `skipped_ids`。

### 4.7 `GET /api/health`

返回 `{"status":"ok"}`。

## 5. 性能预算（判分口径）

判分器在请求前后对 SQLite 驱动层插桩，**只统计该次 HTTP 请求期间**由应用执行、从数据库取回的数据：

- **语句数**：`cursor.execute` / `executemany` 的次数；以 `PRAGMA`、`BEGIN`、`COMMIT`、`ROLLBACK`、`SAVEPOINT`、
  `RELEASE` 开头的语句不计入，也不计入其取行数。
- **取行数**：游标 `fetchone` / `fetchmany` / `fetchall` / 迭代返回的行数之和（`COUNT(*)` 返回的 1 行也计入）。
- 判分库规模：24 个站点、每站 8 个设备、每设备 720 条读数（共 138,240 条）、3,000 条告警。

| 编号 | 请求（判分库上） | 语句数上限 | 取行数上限 |
|---|---|---|---|
| B1 | `GET /api/sites` | 4 | 120 |
| B2 | `GET /api/sites/{id}/dashboard?days=31` | 8 | 200 |
| B3 | `GET /api/alarms`：任意 `page` / `page_size` / 过滤组合 | 5 | `page_size + 10` |
| B4 | `POST /api/alarms/ack`：≤ 100 个 id | 4 | `3 × 去重后 id 数 + 10` |

判分器对 B3 至少覆盖：默认第 1 页（`page_size=20`）、深页（`page=50, page_size=50`）、
组合过滤（`status=open&severity=critical&site_id=3&page_size=100`）与 `q` 搜索。
实现方式不限（SQLAlchemy Core/ORM、原生 SQL、CTE、窗口函数均可），但结果必须与第 4 节完全一致。
**在 Python 里取回全部行再切片/聚合仍会超过取行数上限。**

## 6. 前端交互契约

页面标题为「光伏运维告警中心」。页面由筛选区、汇总区、告警表格、分页区与操作反馈组成，**所有用户可见文案为中文**。
告警表格使用标准表格语义（`table` / `row` / `columnheader` 或等价 ARIA 角色）；CSS 类名不属于必须保持的契约：

| 元素 | 文案 / 可访问名称 |
|---|---|
| 筛选下拉 | 可访问名称分别为「站点」「状态」「级别」；站点选项首项「全部站点」，状态选项「全部状态 / 待确认 / 已确认 / 已解决」，级别选项「全部级别 / 严重 / 警告 / 提示」 |
| 搜索框 | 可访问名称「搜索告警内容或设备序列号」 |
| 汇总区 | 区域的可访问名称为「告警汇总」；三个条目按「标签在前、数值在后」显示「待确认」+ `summary.open`、「已确认」+ `summary.acked`、「已解决」+ `summary.resolved`（如「待确认 15」） |
| 表头 | 「选择」「告警编号」「站点」「设备」「级别」「内容」「状态」「发生时间」 |
| 行内容 | 复选框（可访问名称 `选择告警 <id>`）、id、`site_name`、`device_serial`、级别中文标签、`message`、状态中文标签、`opened_at` |
| 状态标签 | `open`→「待确认」、`acked`→「已确认」、`resolved`→「已解决」 |
| 级别标签 | `critical`→「严重」、`warning`→「警告」、`info`→「提示」 |
| 操作按钮 | 「确认选中」（未选中任何行时禁用） |
| 分页 | 按钮「上一页」「下一页」与文本「第 X / Y 页」，`Y = max(total_pages, 1)`；首页「上一页」禁用，末页「下一页」禁用 |
| 状态文案 | 「加载中…」「暂无告警」「加载失败」+「重试」按钮；确认成功反馈「已确认 N 条告警」（N 为响应 `updated_count`），确认失败反馈「确认失败，请重试」 |

行为契约（均为判分点）：

1. **首屏请求**：挂载时只请求 `GET /api/sites` 与 `GET /api/alarms`（当前页面与筛选）；不得为每一行再请求详情接口。
   服务端默认 `page=1`、`page_size=20`；客户端在默认值时可省略对应参数，判分按服务端默认值等价判定。
2. **搜索防抖**：搜索框输入变化后等待 300 毫秒再发起告警列表请求；300 毫秒内的连续输入合并为一次请求，
   请求参数 `q` 为最后一次输入内容。非搜索类的筛选/翻页变化立即生效。
3. **筛选与翻页**：任一筛选条件变化时页码重置为 1；翻页请求携带新的 `page`；请求参数与筛选区当前值一致。
4. **过期响应**：只有最后一次请求对应的响应可以更新界面。较早请求的响应晚到时必须被忽略（中止或丢弃均可），
   不得覆盖较新的结果。
5. **批量确认**：勾选 N 行后点击「确认选中」，只发起**一次** `POST /api/alarms/ack`（`ids` 为所选行），
   成功后用响应 `updated` 就地更新对应行（状态变为「已确认」）、显示「已确认 N 条告警」、清空选择；
   **不得**再请求 `GET /api/alarms` 列表。失败时显示「确认失败，请重试」，行状态与选择保持不变。
6. **错误与空态**：列表请求失败时显示「加载失败」与「重试」，点击「重试」重新发起同一查询并在成功后恢复表格；
   列表为空显示「暂无告警」；请求进行中显示「加载中…」。
7. **数据渲染**：表格按响应顺序逐行渲染，不显示原始英文枚举值（`open`、`acked`、`resolved`、`critical`、`warning`、`info`）。
   行内数据（站点名、设备序列号、中文告警内容）与中文文案渲染后不得出现连续 4 个以上拉丁字母的单词。

前端使用相对路径请求同源 `/api/...`。可继续使用 React 18 + TypeScript，不新增依赖。

## 7. 验收方式

判分由外部评审环境使用随题包交付的独立判分器执行；做题者拿到的初始 workspace 不包含判分器源码。
判分由 51 条后端检查、12 条前端组件检查和 7 条真实浏览器 E2E 检查组成（合计 70 项）：

1. **后端判分**（pytest）：站点列表与看板的字面期望（含整小时与 +330/-330 分钟半小时偏移的本地日边界、并列取前 5、空站/无读数）、
   告警列表筛选/排序/分页/`q` 字面搜索、单条与批量确认语义、并发确认、性能预算 B1–B4、空库启动与包完整性；
2. **前端判分**（Vitest + jsdom）：首屏请求数、300ms 防抖、过期响应忽略、筛选与翻页参数（默认分页参数可省略）、
   汇总区数值随响应 `summary` 更新、批量确认请求数与就地更新、加载/空/错误/重试状态、中文文案与无英文枚举泄漏；
3. **真实浏览器 E2E**（Playwright + Chromium/Edge）：在真实构建产物与真实 FastAPI 服务上走主视图（按表格语义定位，不绑定 CSS 类名）、
   搜索防抖、翻页、汇总数值、批量确认、空态与错误重试，并统计浏览器实际发出的请求数。

判分器只读取仓库内代码与测试数据，不访问网络以外的资源；判分库由判分器临时生成，不会修改 `data/` 下的演示库。
判分器入口与分组由外部评审环境管理。性能预算 B1–B4 是验收的硬指标：
任意一条超预算即该项判分失败，即使响应内容正确。

## 8. 本地自测建议

- 前端可见冒烟测试：`cd frontend && pnpm install --frozen-lockfile && pnpm test`。
- 手工启动后端：按第 2 节创建虚拟环境并安装 `backend\requirements.txt` 后启动 uvicorn；
  演示库已包含 16 个站点、96 台设备、69,120 条读数与 1,200 条告警，可直接在浏览器中打开 `/` 自测。
- 重写演示库：`.venv\Scripts\python.exe scripts\seed_demo.py --reset`（固定种子 18961，结果确定）。
- 交付前建议按第 4–6 节逐条对照清单与性能预算自查；判分器不在做题者 workspace 中。

## 9. 交付要求

直接修改本仓库的 `backend/app/` 与 `frontend/src/`（`frontend/package.json` 的依赖与锁文件保持不变）。
完成后仓库应能：在全新 clone 上按第 2 节安装依赖并启动，并满足第 4–6 节的全部契约与第 5 节的性能预算。
不要在代码中写入任何真实的账号、口令或外部服务地址；演示数据全部为合成数据。
