# 栏目与频道元数据设置（S6-POD-032）

播客后台的「栏目 / 频道元数据」模块：在 `podcast_columns` 上补齐 Apple Podcasts 订阅源字段，提供
仅 `podcast_admin` 可用的管理接口与工作台设置页，并在保存时写入审计日志、投递 Feed 重建任务。

仓库内所有栏目、作者、机构、版权、封面、链接均为虚构演示数据，不包含任何客户真实名称。

## 交付内容

| 层 | 内容 |
| --- | --- |
| 数据模型 | `podcast_columns` 新增 10 个 feed 字段；新增 `podcast_column_audit_logs`、`feed_rebuild_jobs` |
| 迁移 | Alembic 3 个版本：基线、feed 字段（含联系人回填）、审计与重建任务 |
| 接口 | `GET /api/admin/podcast/columns`、`GET /api/admin/podcast/categories`、`GET /api/admin/podcast/columns/{code}/audit`、`PATCH /api/admin/podcast/columns/{code}`、`POST /api/admin/podcast/columns/{code}/cover` |
| 公开订阅源 | `GET /api/podcast/orgs/{org_id}/columns/{code}/feed.xml`，渲染 RSS 2.0 + `itunes:` 标签 |
| 工作台页面 | `/podcast/settings/columns`：栏目卡片、编辑表单、封面上传、订阅链接一键复制 |
| 测试 | pytest 35 例（SQLite 与 PostgreSQL 16 双跑）、vitest 12 例（封面校验、权限、审计） |

## 目录结构

```text
app/
  config.py               # 全部配置来自环境变量
  db.py                   # 引擎 / 会话工厂 / Base
  models.py               # PodcastColumn / PodcastColumnAuditLog / FeedRebuildJob
  schemas.py              # PATCH 白名单校验（extra=forbid）
  auth.py                 # S2-IAM 接入桩：身份解析与 podcast_admin 判定
  deps.py                 # FastAPI 依赖
  apple_categories.py     # Apple Podcasts 分类表与默认值
  services/
    columns.py            # 序列化、PATCH 应用、审计差异计算
    audit.py              # 审计记录写入
    rebuild.py            # Feed 重建任务投递桩
    feed.py               # RSS / itunes 渲染
    cover.py              # 封面尺寸与类型校验
  routers/admin_columns.py  # 管理接口
  routers/public_feed.py    # 公开订阅源
  seed.py                   # 虚构演示栏目
migrations/                 # Alembic 环境与 3 个版本
scripts/seed_demo.py        # 演示数据脚本
tests/                      # pytest：接口、权限、Feed、封面
web/                        # Vite + React 18 + TDesign 设置页与 vitest
docs/ACCEPTANCE.md          # 逐条验收对照与实测记录
docs/checks/                # 实测日志
```

## 环境要求

- Python 3.11+
- PostgreSQL 16（生产 / 集成测试）或 SQLite（本地快速验证）
- Node.js 18+（前端构建与测试）

## 后端快速开始

```powershell
python -m pip install -r requirements.txt
$env:DATABASE_URL = "postgresql+psycopg://podcast_app:***@db.example.internal:5432/podcast"
python -m alembic upgrade head
python scripts/seed_demo.py
python -m uvicorn app.main:app --host 0.0.0.0 --port 8080
```

不设置 `DATABASE_URL` 时退化为 SQLite 文件 `var/podcast_columns.db`；表结构由 Alembic 创建，
不要在业务代码里调用 `create_all`。

### 环境变量

| 变量 | 必填 | 说明 |
| --- | --- | --- |
| `DATABASE_URL` | 否 | SQLAlchemy URL，默认 SQLite 文件 |
| `PODCAST_FEED_PUBLIC_BASE_URL` | 否 | 订阅链接前缀，默认 `https://feeds.example.com` |
| `PODCAST_FEED_OWNER_NAME` | 否 | Feed 所有者默认名称 |
| `PODCAST_FEED_OWNER_CONTACT` | 否 | `itunes:owner` 联系方式默认值；建行与迁移回填时写入栏目，接口不回明文 |
| `PODCAST_FEED_OWNER_EMAIL` | 否 | 同上，渲染时作为 `itunes:owner/itunes:email` 的回退值 |
| `PODCAST_MEDIA_ROOT` | 否 | 封面上传落盘目录，默认 `./var/media` |
| `PODCAST_MEDIA_URL_PREFIX` | 否 | 封面对外 URL 前缀，默认 `/media` |
| `FEED_REBUILD_MODE` | 否 | 重建分派模式：`inline` / `queued` / `noop`，默认 `queued` |
| `PODCAST_FEED_STORAGE_DIR` | 否 | `inline` 模式写 `feed.xml` 的目录，默认 `./var/feeds` |
| `PODCAST_FEED_DISPATCH_LOG_DIR` | 否 | `queued` 模式队列文件目录，默认 `app/logs` |
| `PODCAST_FEED_DISPATCH_URL` | 否 | 设置后 `queued` 改为 HTTP POST 该地址；未设置则写队列日志 |
| `IAM_MODE` | 否 | `real`（默认，fail-closed）或 `stub`（仅本地/联调） |
| `IAM_STUB_TOKEN` | 否 | `IAM_MODE=stub` 时必须配置，请求需带同名 `X-IAM-Stub-Token` |
| `PODCAST_COVER_MAX_BYTES` | 否 | 封面单文件上限，默认 10 MiB |

`feed_owner_contact` 在 `podcast_columns` 上有对应列，PATCH 可写（≤255 字符，传 `null` 或空串表示清空）。
响应只回 `feed_owner_contact_configured` 布尔值，不回明文，页面显示「已配置 / 未配置」；
审计记录写入「已设置 / 已清空」而不落明文。环境变量只在建行与迁移回填时作为默认值。

## 身份与权限

本模块不实现登录。默认 `IAM_MODE=real`，此时不信任任何请求头，所有管理接口返回
`503 iam_not_configured`（fail-closed），必须由 S2-IAM 网关接入后才可用。

本地联调可显式设 `IAM_MODE=stub`，此时还必须配置 `IAM_STUB_TOKEN`，并且请求携带
`X-IAM-Stub-Token` 且与配置值一致，否则同样返回 503；未配置 `IAM_STUB_TOKEN` 时不信任任何头。
通过后按以下请求头解析身份：

| 请求头 | 含义 |
| --- | --- |
| `X-Operator-Id` | 操作人 ID，缺失返回 401 |
| `X-Operator-Roles` | 逗号分隔角色，需含 `podcast_admin` / `podcast_editor` / `podcast_viewer` |
| `X-Org-Id` / `X-Site-Id` | 租户与站点范围；跨租户访问按不存在处理 |
| `X-IAM-Stub-Token` | 仅 `IAM_MODE=stub` 使用，需等于 `IAM_STUB_TOKEN` |

`PATCH` 与封面上传要求 `podcast_admin`：缺少该角色返回 403，且不会产生任何写入或重建任务。
`podcast_editor` / `podcast_viewer` 可以读取栏目与订阅链接。接入正式 IAM 时替换 `app/auth.py`
中的 `get_principal`，路由与测试无需改动。

## 接口

### 列表

```http
GET /api/admin/podcast/columns
X-Operator-Id: demo-admin
X-Operator-Roles: podcast_admin
X-Org-Id: 0b6f7c2e-3a41-4d58-9c1e-6f2a8d4b7e10
X-Site-Id: 3d2c1b0a-9f8e-4d7c-b6a5-142536475869
```

响应 `{"items": [...], "total": N}`，每条含 `feed_title`、`feed_description`、`feed_author`、
`feed_category`（`primary` + `subcategory`）、`feed_explicit`、`feed_copyright`、`feed_image_url`、
`feed_owner_contact_configured`、`default_distribution_channels`、`feed_url`、`updated_at`、`last_audit_id`。

### 修改

```json
PATCH /api/admin/podcast/columns/founder-voice
{
  "feed_title": "创始人会客厅",
  "feed_description": "虚构的创业访谈节目。",
  "feed_category": {"primary": "Business", "subcategory": "Entrepreneurship"},
  "default_distribution_channels": ["apple_podcasts", "spotify"]
}
```

字段校验：

- 只接受上表字段，额外字段直接 422（`extra=forbid`），避免越权改 `code`、`org_id`、`status`。
- `feed_description` 超过 4000 字符返回 422。
- `feed_category.primary` 必须是 Apple 分类表主类，`subcategory` 必须属于该主类（或为空）。
- `default_distribution_channels` 只能取 `apple_podcasts` / `spotify` / `xiaoyuzhou` / `rss_self_hosted`。
- `feed_owner_contact` 最多 255 字符；写入后响应仍只回 `feed_owner_contact_configured`，不包含明文。

成功响应为更新后的栏目，并附带 `audit_id`、`feed_rebuild_job_id`、`feed_rebuild_mode`、
`feed_rebuild_dispatched` 与 `feed_rebuild_target`。一次保存按以下顺序完成：
1. 更新栏目行；2. 写入 `podcast_column_audit_logs`（`changed_fields` 记录字段级 from/to，
   `_feed_rebuild` 记录任务号、模式与分派结果）；3. 写入 `feed_rebuild_jobs` 并调用
   `dispatch_feed_rebuild` 实际触发重建；4. 提交事务。

分派失败时整体回滚，另起事务把该任务记为 `failed`，接口返回 `502 feed_rebuild_failed`。

### Feed 重建分派

`dispatch_feed_rebuild` 按 `FEED_REBUILD_MODE` 选择后端：

| 模式 | 行为 |
| --- | --- |
| `inline` | 立即渲染 `feed.xml` 到 `PODCAST_FEED_STORAGE_DIR/<org>/<code>/feed.xml`，追加分派日志 |
| `queued` | 调 `publish_feed_rebuild`：设置 `PODCAST_FEED_DISPATCH_URL` 时 POST 该地址（非 2xx 视为失败），否则写 `PODCAST_FEED_DISPATCH_LOG_DIR/feed-rebuild-queue.log` 供 worker 消费 |
| `noop` | 只记录任务（`skipped`），返回 `feed_rebuild_dispatched=false` |

任务行最终状态为 `dispatched` / `skipped` / `failed`；测试用 spy 断言 PATCH 后恰好分派一次，
并覆盖三种模式与失败回滚。

### 封面上传

`POST /api/admin/podcast/columns/{code}/cover`，`multipart/form-data` 字段 `file`。
上传安全策略（服务端）：

- `Content-Type` 白名单仅 `image/png`、`image/jpeg`、`image/webp`；
- 用 Pillow 真实解码并 `verify()`，声明类型与解码格式不一致返回 400 `mime_mismatch`；
- 非图片字节 400 `undecodable`，超过 `PODCAST_COVER_MAX_BYTES` 返回 413 `too_large`；
- 正方形且边长 1400–3000，否则 422 `not_square` / `out_of_range`；
- 文件名完全由服务端生成（UUID + 解码出的扩展名），客户端文件名不参与路径；
- 拒绝含 `..`、`/`、`\` 的上传文件名（400 `invalid_filename`），落盘路径再次校验必须位于
  `PODCAST_MEDIA_ROOT` 内（400 `invalid_storage_path`）。

通过后写入 `PODCAST_MEDIA_ROOT`，栏目 `feed_image_key` 记录相对路径，接口返回新的 `feed_image_url`。
测试覆盖伪装 MIME、非图片字节、超尺寸、路径穿越文件名与服务器生成文件名，且断言失败时不落盘。

## 订阅源渲染

`GET /api/podcast/orgs/{org_id}/columns/{code}/feed.xml` 输出 RSS 2.0：

- `<channel><title>` 取 `feed_title`，为空回退栏目名；`<itunes:author>` 取 `feed_author`。
- `<description>` 取 `feed_description`（截断到 4000），`<itunes:explicit>` 输出 `true` / `false`。
- `<itunes:category text="主类">` 存在子类时嵌套 `<itunes:category text="子类" />`；子类为空只渲染主类，不回退默认子类。
- `<itunes:owner><itunes:name>` 取栏目 `feed_owner_name`（为空回退环境变量）；`<itunes:email>` 取栏目
  `feed_owner_contact`（含 `@` 时）或 `PODCAST_FEED_OWNER_EMAIL`；未配置时页面显示「未配置」。
- `<itunes:image href>` 取封面公网地址；`<copyright>` 取 `feed_copyright`。

修改 `feed_title` 后该地址的 `<channel><title>` 立即变化，集成测试 `tests/test_feed.py` 覆盖这条链路。

## 工作台页面

`web/` 是可直接嵌入后台工作台的独立 Vite 应用，路由约定为 `/podcast/settings/columns`。

```powershell
cd web
npm install
npm test        # vitest run
npm run build   # tsc --noEmit && vite build
npm run dev     # 默认 5173
```

页面能力：

- 栏目卡片：封面缩略图、状态、Apple 分类、联系方式配置状态、默认分发渠道、订阅链接输入框。
- 「复制链接」写入剪贴板；不可用时提示手动复制。
- 「编辑元数据」弹出表单：标题、作者、描述（实时 4000 字计数）、所有者名称、分类主/子联动、
  版权、explicit 开关、默认分发渠道多选、封面上传、最近修改记录。
- 封面前端校验：读取图片真实像素后判断是否为正方形且边长在 1400–3000 之间；不满足时只显示
  错误文案，**不发起上传请求**，服务端仍有同等校验兜底。
- 无 `podcast_admin` 角色的账号看不到「编辑元数据」，页面顶部提示只读。

身份由宿主注入 `window.__PODCAST_SESSION__`；独立运行时使用内置的虚构演示身份。
API 前缀可用 `VITE_API_BASE` 指向网关。

## 测试与实测记录

### pytest（SQLite）

```powershell
cd E:\AI接单\Clawhunt\delivery\work\2732\repo
python -m pytest -q
```

结果：`51 passed`（约 25s）。覆盖 PATCH 白名单与 4000 限制、联系方式写入/脱敏、跨租户隔离、
分类校验、审计字段与 diff、重建三模式分派与失败回滚、Feed 渲染、封面尺寸/伪装 MIME/路径穿越拦截、
IAM fail-closed 与四种角色的鉴权矩阵。

### pytest（PostgreSQL 16）

```powershell
$env:TEST_DATABASE_URL = "postgresql+psycopg://podcast_app:***@db.example.internal:5432/podcast_test"
python -m pytest -q
```

结果：`51 passed`（约 88s）。同一套用例在 PG16 上验证 `UUID` / `JSONB` / `TIMESTAMPTZ` 与唯一索引行为。

### 迁移

```powershell
$env:DATABASE_URL = "postgresql+psycopg://podcast_app:***@db.example.internal:5432/podcast"
python -m alembic upgrade head
```

结果：`alembic_version = 0003_audit_rebuild`，`podcast_columns` 23 列，4 张表。

### vitest

```powershell
cd web
npm test
```

覆盖：1000×1000 与 2000×1500 在前端被拦截且不调用上传接口、合法封面只上传一次、分类与渠道 payload
白名单、无 `podcast_admin` 时无编辑入口且不发起 PATCH、PATCH 成功后展示审计编号并刷新修改记录、
PATCH 失败时展示错误且不出现审计编号。

## 验收对照

| 验收项 | 实现 | 证据 |
| --- | --- | --- |
| 非 `podcast_admin` PATCH 返回 403 | `app/auth.py` + `app/routers/admin_columns.py` | `tests/test_columns_api.py::test_patch_requires_podcast_admin`、`tests/test_auth.py` |
| 1000×1000 / 非正方形封面被拦截，不发请求 | `web/src/utils/coverValidation.ts` + `CoverUploader` | `web/src/__tests__/coverValidation.test.ts`、`coverUploader.test.tsx` |
| 改 `feed_title` 后订阅源 `<channel><title>` 更新 | `app/services/feed.py` | `tests/test_feed.py::test_feed_channel_title_follows_patch` |
| 写审计日志 | `app/services/audit.py` | `tests/test_columns_api.py` 审计断言 |
| 触发 Feed 重建 | `app/services/rebuild.py` | PATCH 响应 `feed_rebuild_job_id` + 任务行断言 |
| 联系方式 PATCH 可写、响应只回配置状态 | schema 白名单 + 序列化只输出 configured + 审计脱敏 | `tests/test_columns_api.py::test_patch_writes_owner_contact_without_echoing_it`、`test_patch_clears_owner_contact`、`test_owner_contact_audit_is_masked` |

逐条实测记录见 `docs/ACCEPTANCE.md`。

## 字体与许可证

仓库不打包任何字体文件：页面使用系统字体栈（PingFang SC / Microsoft YaHei / Noto Sans CJK SC），
等宽部分使用 Consolas / Courier New，均为操作系统自带，无额外分发义务。

运行时依赖许可证：FastAPI（MIT）、SQLAlchemy（MIT）、Alembic（MIT）、Pydantic（MIT）、
psycopg（LGPL-3.0）、React（MIT）、TDesign React（MIT）、Vite（MIT）、Vitest（MIT）、
Testing Library（MIT）。未引入 GPL/AGPL 组件。

## 设计与已知限制

- **审计粒度**：按数据库列名记录（`feed_category`、`feed_subcategory` 分开），便于回放；
  一次 PATCH 只写一条审计，`changed_fields` 内为字段级 from/to。
- **重建任务**：`FEED_REBUILD_MODE` 只控制标记方式，仓库内不含真实 CDN 刷新；任务表是接入点，
  后台 worker 读取 `feed_rebuild_jobs.status = 'pending'` 后调用既有发布流水线。
- **封面存储**：本地目录实现，生产环境应替换为对象存储；`cover.py` 的校验逻辑可直接复用。
- **测试数据库**：`tests/conftest.py` 会在测试库上 `drop_all` 再建表，禁止指向共享库。
- **未包含**：栏目创建 / 删除、Feed 分页与音频条目管理、多语言文案，均不属于本工单范围。
