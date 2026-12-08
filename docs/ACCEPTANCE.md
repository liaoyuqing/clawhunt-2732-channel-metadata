# 验收对照与实测记录（S6-POD-032）

本文档记录每条验收项的对应实现、测试用例与实测输出。命令均在仓库根目录 `E:\AI接单\Clawhunt\delivery\work\2732\repo` 下执行。

## 环境

| 项 | 版本 |
| --- | --- |
| OS / Shell | Windows + PowerShell 5.1 |
| Python | 3.11.9 |
| FastAPI / SQLAlchemy / Alembic / Pydantic | 0.165.2 / 2.1.10 / 1.20.1 / 2.14.4 |
| pytest / httpx | 8.4.2 / 0.29.0 |
| PostgreSQL | 16.16（含 pgvector），独立测试库 |
| Node.js / npm | 26.13.1 / 11.20.0 |

## 1. 非 podcast_admin 的 PATCH 返回 403

实现：`app/auth.py` 解析网关注入的 `X-Operator-Id` / `X-Operator-Roles` / `X-Org-Id` / `X-Site-Id`；
`PATCH /api/admin/podcast/columns/{code}` 依赖 `require_podcast_admin`，缺少 `podcast_admin` 角色时在
读取请求体和落库之前返回 403；缺少身份头返回 401；跨租户按 404 处理。

用例：

- `tests/test_columns_api.py::test_patch_requires_podcast_admin`：`podcast_editor` 与 `podcast_viewer` PATCH 均为 403，且数据库行与审计表无变化。
- `tests/test_columns_api.py::test_patch_requires_identity`：无身份头 401。
- `tests/test_columns_api.py::test_patch_is_scoped_to_organisation`：他租户同 code 栏目 404。
- `tests/test_auth.py`：`test_podcast_roles_can_read`、`test_incomplete_or_unknown_identity_is_rejected`、`test_admin_role_wins_over_editor_when_both_present`。
- 前端 `web/src/__tests__/settingsPage.test.tsx::hides every edit affordance for an operator without podcast_admin`：无 `podcast_admin` 时不渲染「编辑元数据」，也不调用 `patchColumn`。

实测：

```text
$ python -m pytest -q tests/test_columns_api.py tests/test_auth.py
35 passed
```

## 2. 1000×1000 或非正方形封面：前端提示且不发请求

实现：`web/src/utils/coverValidation.ts` 先读图片真实像素，再判断
`width === height` 且 `1400 <= width <= 3000`。`CoverUploader` 只有校验通过才调用上传回调；
校验失败仅设置错误文案，`upload` 调用次数为 0。服务端 `app/services/cover.py` 用同样规则兜底，
PNG / JPEG 之外的类型与其他尺寸均 422。

用例：

- `web/src/__tests__/coverValidation.test.ts`：1400 与 3000 边界通过；1000×1000、1600×1200、3001×3001、0×0、NaN 全部拒绝。
- `web/src/__tests__/coverUploader.test.tsx::shows an error for a 1000x1000 cover and never calls the API`：探针返回 1000×1000，断言 `upload` 未调用。
- `web/src/__tests__/coverUploader.test.tsx::shows an error for a non-square cover and never calls the API`：2000×1500，断言 `upload` 未调用。
- `web/src/__tests__/coverUploader.test.tsx::uploads exactly once when the cover is valid`：2000×2000 只调用一次。
- `tests/test_cover.py::test_non_square_cover_is_rejected`、`test_cover_out_of_range_is_rejected`、`test_cover_rejects_unsupported_type`：服务端同等拒绝。

实测：

```text
$ cd web; npx vitest run
Test Files  3 passed (3)
     Tests  13 passed (13)
```

## 3. 修改 feed_title 后订阅源 channel title 更新

实现：`app/services/feed.py` 每次请求按栏目当前字段渲染 RSS，`<channel><title>` 优先取 `feed_title`，
为空回退栏目名；`<itunes:author>`、`<itunes:summary>`、`<itunes:explicit>`、`<itunes:category>`、
`<itunes:owner>`、`<itunes:image>`、`<copyright>` 同步来自 feed 字段。

用例：

- `tests/test_feed.py::test_feed_channel_title_follows_patch`：PATCH 改 `feed_title` 后请求
  `GET /api/podcast/orgs/{org_id}/columns/{code}/feed.xml`，断言 `<channel><title>` 为新值；改分类后再断言分类标签变化。
- `tests/test_feed.py::test_feed_renders_channel_metadata`：全部 iTunes 标签一次性校验。
- `tests/test_feed.py::test_feed_escapes_xml_special_characters`：`&`、`<` 正确转义。
- `tests/test_feed.py::test_feed_unknown_column_returns_404`：未知 code 404。

## 4. 写审计日志 + 触发 Feed 重建

实现：PATCH 在同一事务内更新栏目、写 `podcast_column_audit_logs`（字段级 `changed_fields` from/to）、
写 `feed_rebuild_jobs`（`status = 'pending'`）。响应返回 `audit_id` 与 `feed_rebuild_job_id`。
审计按数据库列名记录：分类变更同时出现 `feed_category` 与 `feed_subcategory`。

用例：

- `tests/test_columns_api.py::test_patch_updates_metadata_and_writes_audit`：断言审计行 actor / action / changed_fields 与重建任务行。
- `tests/test_columns_api.py::test_audit_endpoint_lists_changes`：`GET .../{code}/audit` 返回倒序记录。
- `tests/test_columns_api.py::test_audit_unknown_column_returns_404`。
- 前端 `settingsPage.test.tsx::patches only whitelisted fields and surfaces the audit receipt`：保存后显示审计编号并刷新「最近修改记录」。

## 5. 联系方式只显示配置状态

`feed_owner_contact` 不落栏目行、不在 PATCH 白名单：接口只返回 `feed_owner_contact_configured` 布尔值；
页面显示「已配置 / 未配置」，渲染订阅源时才从 `PODCAST_FEED_OWNER_CONTACT` / `PODCAST_FEED_OWNER_EMAIL` 读取。

用例：`tests/test_columns_api.py::test_owner_contact_is_masked_and_never_returned`、
`test_patch_rejects_owner_contact`（尝试写入该字段返回 422）。

## 6. 字段约束

- `feed_description` ≤ 4000：schema `max_length=4000`，超长 422。用例 `test_patch_rejects_description_over_4000`。
- Apple 分类表主 + 子类：`app/apple_categories.py`，默认 `Business / Entrepreneurship`；非法主类或子类 422。用例 `test_patch_rejects_unknown_apple_category`、`test_categories_endpoint_returns_apple_table`。
- 默认分发渠道：`apple_podcasts` / `spotify` / `xiaoyuzhou` / `rss_self_hosted`，非法值 422。用例 `test_patch_rejects_unknown_distribution_channel`。
- PATCH 未知字段 / 空 body：422。用例 `test_patch_rejects_empty_body`。

## 7. 数据库迁移（PostgreSQL 16 实测）

```powershell
$env:DATABASE_URL = 'postgresql+psycopg://postgres:***@db.example.internal:5432/clawhunt_2732'
python -m alembic upgrade head
```

实测输出（节选，完整见 `docs/checks/pg-schema.txt`）：

```text
== alembic_version ==
0003_audit_rebuild

== tables ==
alembic_version
feed_rebuild_jobs
podcast_column_audit_logs
podcast_columns
```

`podcast_columns` 共 23 列，含 `id uuid`、`created_at timestamp with time zone`、
`feed_description text`、`default_distribution_channels json`，与 SQLite 用例使用同一套 ORM 定义。

## 8. 测试汇总

| 套件 | 命令 | 结果 |
| --- | --- | --- |
| pytest / SQLite | `python -m pytest -q` | 35 passed（7.06s） |
| pytest / PostgreSQL 16 | `$env:TEST_DATABASE_URL=...; python -m pytest -q` | 35 passed（148.65s） |
| vitest | `cd web; npx vitest run` | 13 passed（3 个文件） |
| 前端构建 | `cd web; npm run build` | `tsc --noEmit` 通过，vite 产物 421.85 kB / gzip 132.71 kB |

日志：`docs/checks/pytest-sqlite.log`、`docs/checks/pytest-postgres16.log`、`docs/checks/pg-schema.txt`。

一键复跑：`powershell -ExecutionPolicy Bypass -File scripts\run-tests.ps1`（PG 需额外 `-Postgres` 并设置 `TEST_DATABASE_URL`）。

## 已知缺口 / 风险

1. 身份解析是 S2-IAM 接入桩，正式环境需替换 `app/auth.py::resolve_operator` 为网关签名校验；当前信任请求头，仅适用于网关已鉴权的内网部署。
2. Feed 重建是任务投递桩，仓库内不含 CDN 刷新 worker；`feed_rebuild_jobs` 是后续 worker 的接入点。
3. 封面写入本地目录（`PODCAST_MEDIA_ROOT`），生产建议换对象存储；校验逻辑可复用。
4. `tests/conftest.py` 在测试库执行 `drop_all`，禁止把 `TEST_DATABASE_URL` 指向共享或生产库。
5. 未实现栏目新建 / 删除、音频条目管理、多语言文案，均不在本工单范围。
6. 页面为独立 Vite 应用，路由 `/podcast/settings/columns` 由宿主后台挂载；仓库内用 `window.__PODCAST_SESSION__` 接收宿主身份。
