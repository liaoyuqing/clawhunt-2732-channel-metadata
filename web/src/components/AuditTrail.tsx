import type { AuditEntry } from '../types'

export interface AuditTrailProps {
  entries: AuditEntry[]
  loading: boolean
}

function renderValue(value: unknown): string {
  if (value === null || value === undefined || value === '') {
    return '空'
  }
  if (Array.isArray(value)) {
    return value.join('、')
  }
  if (typeof value === 'object') {
    return JSON.stringify(value)
  }
  return String(value)
}

interface RebuildMeta {
  job_id?: string
  mode?: string
  dispatched?: boolean
}

function renderRebuild(entry: AuditEntry) {
  const meta = (entry.changed_fields as Record<string, unknown>)['_feed_rebuild'] as
    | RebuildMeta
    | undefined
  if (!meta) {
    return null
  }
  const label = meta.dispatched ? '已分派' : '仅记录'
  return (
    <p className="audit-rebuild">
      Feed 重建：{label}（{meta.mode ?? 'unknown'}，任务 {meta.job_id ?? '未知'}）
    </p>
  )
}

export function AuditTrail({ entries, loading }: AuditTrailProps) {
  return (
    <section className="audit-trail" aria-live="polite">
      <h3>最近修改记录</h3>
      {loading ? <p>加载中…</p> : null}
      {!loading && entries.length === 0 ? <p>暂无修改记录。</p> : null}
      <ul data-testid="audit-list">
        {entries.map((entry) => (
          <li key={entry.id}>
            <div className="audit-head">
              <strong>{entry.actor_id}</strong>
              <span>{new Date(entry.created_at).toLocaleString('zh-CN')}</span>
            </div>
            <p className="audit-changes">
              {Object.entries(entry.changed_fields)
                .filter(([field]) => !field.startsWith('_'))
                .map(
                  ([field, change]) =>
                    field +
                    '：' +
                    renderValue(change.from) +
                    ' → ' +
                    renderValue(change.to),
                )
                .join('；')}
            </p>
            {renderRebuild(entry)}
          </li>
        ))}
      </ul>
    </section>
  )
}
