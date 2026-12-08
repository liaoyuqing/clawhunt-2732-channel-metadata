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

实现：`app/auth.py` 先过 IAM 闸门（默认 `IAM_MODE=real` 一律 503，`stub` 需 `X-IAM-Stub-Token` 匹配
`IAM_STUB_TOKEN`），通过后再解析网关注入的 `X-Operator-Id` / `X-Operator-Roles` / `X-Org-Id` / `X-Site-Id`；
`PATCH /api/admin/podcast/columns/{code}` 依赖 `require_podcast_admin`，缺少 `podcast_admin` 角色时在
读取请求体和落库之前返回 403；通过闸门但缺少身份头返回 401；跨租户按 404 处理。

用例：

- `tests/test_columns_api.py::test_patch_requires_podcast_admin`：`podcast_editor` 与 `podcast_viewer` PATCH 均为 403，且数据库行与审计表无变化。
- `tests/test_columns_api.py::test_patch_requires_identity`：无身份头且未过 IAM 闸门，503 `iam_not_configured`。
- `tests/test_auth.py::test_real_iam_mode_refuses_every_request`、`test_stub_mode_without_configured_token_trusts_nothing`、`test_stub_mode_requires_matching_header_token`：IAM fail-closed。
- `tests/test_columns_api.py::test_patch_is_scoped_to_organisation`：他租户同 code 栏目 404。
- `tests/test_auth.py`：`test_podcast_roles_can_read`、`test_incomplete_or_unknown_identity_is_rejected`、`test_admin_role_wins_over_editor_when_both_present`。
- 前端 `web/src/__tests__/settingsPage.test.tsx::hides every edit affordance for an operator without podcast_admin`：无 `podcast_admin` 时不渲染「编辑元数据」，也不调用 `patchColumn`。

实测：

```text
$ python -m pytest -q
51 passed in 24.71s
```

## 2. 1000×1000 或非正方形封面：前端提示且不发请求

实现：`web/src/utils/coverValidation.ts` 先读图片真实像素，再判断
`width === height` 且 `1400 <= width <= 3000`。`CoverUploader` 只有校验通过才调用上传回调；
校验失败仅设置错误文案，`upload` 调用次数为 0。服务端 `app/services/cover.py` 用 Pillow 真实解码兜底：
类型不在 `image/png|jpeg|webp` 返回 400，声明 MIME 与解码格式不符 400，非图片字节 400，
超过上限 413，非正方形 / 越界 422。

用例：

- `web/src/__tests__/coverValidation.test.ts`：1400 与 3000 边界通过；1000×1000、1600×1200、3001×3001、0×0、NaN 全部拒绝。
- `web/src/__tests__/coverUploader.test.tsx::shows an error for a 1000x1000 cover and never calls the API`：探针返回 1000×1000，断言 `upload` 未调用。
- `web/src/__tests__/coverUploader.test.tsx::shows an error for a non-square cover and never calls the API`：2000×1500，断言 `upload` 未调用。
- `web/src/__tests__/coverUploader.test.tsx::uploads exactly once when the cover is valid`：2000×2000 只调用一次。
- `tests/test_cover.py::test_non_square_cover_is_rejected`、`test_cover_out_of_range_is_rejected`、`test_cover_rejects_unsupported_type`：服务端同等拒绝。
- 上传安全：`test_cover_rejects_mime_spoofing`（PNG 伪装 JPEG → 400 `mime_mismatch`）、
  `test_cover_rejects_non_image_bytes`（400 `undecodable`）、`test_cover_rejects_oversized_upload`（413 `too_large`）、
  `test_cover_rejects_path_traversal_filename`（`../../evil.png` → 400 `invalid_filename`）、
  `test_stored_name_is_generated_by_the_server`（落盘名为 32 位 hex + 解码扩展名）；失败用例均断言不落盘。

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

实现：PATCH 依次更新栏目、写 `podcast_column_audit_logs`（字段级 `changed_fields` from/to，另含
`_feed_rebuild` 元数据）、写 `feed_rebuild_jobs`，随后调用 `dispatch_feed_rebuild` 真正分派：
`inline` 立即渲染 `feed.xml` 到 `PODCAST_FEED_STORAGE_DIR`，`queued` 调 `publish_feed_rebuild`
（HTTP 端点或队列日志），`noop` 只记录。响应返回 `audit_id`、`feed_rebuild_job_id`、
`feed_rebuild_mode`、`feed_rebuild_dispatched`、`feed_rebuild_target`。分派失败整体回滚，
另起事务把任务记为 `failed`，接口 502 `feed_rebuild_failed`。
审计按数据库列名记录：分类变更同时出现 `feed_category` 与 `feed_subcategory`。

用例：

- `tests/test_columns_api.py::test_patch_updates_metadata_and_writes_audit`：断言审计行 actor / action / changed_fields 与重建任务行（`dispatched`）。
- `tests/test_rebuild_dispatch.py::test_patch_dispatches_the_job_exactly_once`：spy 断言 PATCH 后恰好调用 1 次，参数含 job id 与 column code。
- `test_queued_mode_publishes_the_payload`：queued 模式 `publish_feed_rebuild` 被调用且 payload 含 job id / code / 新标题。
- `test_inline_mode_writes_feed_xml`：inline 模式生成 `feed.xml` 且内容含新标题。
- `test_noop_mode_records_without_dispatching`：noop 返回 `dispatched=false`，任务 `skipped`。
- `test_dispatch_failure_rolls_back_and_marks_job_failed`：分派抛错 → 502、栏目回滚、审计为空、任务 `failed` 且记录错误。
- `tests/test_columns_api.py::test_audit_endpoint_lists_changes`：`GET .../{code}/audit` 返回倒序记录。
- `tests/test_columns_api.py::test_audit_unknown_column_returns_404`。
- 前端 `settingsPage.test.tsx::patches only whitelisted fields and surfaces the audit receipt`：保存后显示审计编号并刷新「最近修改记录」。

## 5. 联系方式：DB 有列、PATCH 可写、响应只回配置状态

`feed_owner_contact` 在 `podcast_columns` 上有独立列（`models.py`、迁移 0002），并在 PATCH 白名单内：
写入长度 ≤255，传 `null` 或空串表示清空，未提供时保留原值。环境变量
`PODCAST_FEED_OWNER_CONTACT` / `PODCAST_FEED_OWNER_EMAIL` 只作为建行（`app/seed.py`）与迁移回填的默认值。

响应仍然只返回 `feed_owner_contact_configured` 布尔值，不包含明文；审计对写入值脱敏为「已设置 /
已清空」；页面显示「已配置 / 未配置」；渲染订阅源时优先用栏目值，未设置再回退环境变量。

用例：`tests/test_columns_api.py::test_patch_writes_owner_contact_without_echoing_it`（200、库内值正确、
响应无明文、configured=true、后续 PATCH 不丢值）、`test_patch_clears_owner_contact`（configured=false）、
`test_owner_contact_audit_is_masked`（审计无明文）、`test_patch_rejects_overlong_owner_contact`（256 字符 422）、
`test_owner_contact_is_masked_and_never_returned`（列表不泄露）。

## 6. 字段约束

- `feed_description` ≤ 4000：schema `max_length=4000`，超长 422。用例 `test_patch_rejects_description_over_4000`。
- Apple 分类表主 + 子类：`app/apple_categories.py`，默认 `Business / Entrepreneurship`；非法主类或子类 422。用例 `test_patch_rejects_unknown_apple_category`、`test_categories_endpoint_returns_apple_table`。
- 默认分发渠道：`apple_podcasts` / `spotify` / `xiaoyuzhou` / `rss_self_hosted`，非法值 422。用例 `test_patch_rejects_unknown_distribution_channel`。
- PATCH 未知字段 / 空 body：422。用例 `test_patch_rejects_empty_body`。
- `feed_owner_contact` 最多 255 字符，可写入与清空；响应只回 configured，审计脱敏。用例见第 5 节。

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
| pytest / SQLite | `python -m pytest -q` | 51 passed（24.71s） |
| pytest / PostgreSQL 16 | `$env:TEST_DATABASE_URL=...; python -m pytest -q` | 51 passed（88.19s） |
| vitest | `cd web; npx vitest run` | 13 passed（3 个文件） |
| 前端构建 | `cd web; npm run build` | `tsc --noEmit` 通过，vite 产物 422.17 kB / gzip 132.88 kB |

日志：`docs/checks/pytest-sqlite.log`、`docs/checks/pytest-postgres16.log`、`docs/checks/pg-schema.txt`。

一键复跑：`powershell -ExecutionPolicy Bypass -File scripts\run-tests.ps1`（PG 需额外 `-Postgres` 并设置 `TEST_DATABASE_URL`）。

## 已知缺口 / 风险

1. 身份解析是 S2-IAM 接入桩：默认 `IAM_MODE=real` 时 fail-closed（全部 503），只有显式 `stub` + `IAM_STUB_TOKEN` 才信任请求头；正式环境需替换 `app/auth.py::get_principal` 为网关签名校验。
2. Feed 重建已按 `inline` / `queued` / `noop` 真正分派，但 `queued` 的默认适配器只写队列日志，仓库内不含消费该队列的 CDN 刷新 worker；设置 `PODCAST_FEED_DISPATCH_URL` 可接入既有队列。
3. 封面写入本地目录（`PODCAST_MEDIA_ROOT`），生产建议换对象存储；校验逻辑可复用。
4. `tests/conftest.py` 在测试库执行 `drop_all`，禁止把 `TEST_DATABASE_URL` 指向共享或生产库。
5. 未实现栏目新建 / 删除、音频条目管理、多语言文案，均不在本工单范围。
6. 页面为独立 Vite 应用，路由 `/podcast/settings/columns` 由宿主后台挂载；仓库内用 `window.__PODCAST_SESSION__` 接收宿主身份。
