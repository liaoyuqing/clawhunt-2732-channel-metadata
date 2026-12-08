import { useCallback, useEffect, useState } from 'react'
import { Button, Loading, Tag } from 'tdesign-react'
import {
  fetchAudit,
  fetchCategories,
  fetchColumns,
  patchColumn,
  uploadCover,
  type OperatorSession,
} from '../api'
import { ColumnCard } from '../components/ColumnCard'
import { ColumnEditDialog } from '../components/ColumnEditDialog'
import type { ImageDimensions } from '../utils/coverValidation'
import type {
  CategoryGroup,
  ColumnPatchPayload,
  ColumnUpdate,
  PodcastColumn,
} from '../types'

export interface PodcastColumnsSettingsProps {
  session: OperatorSession
  probeCover?: (file: File) => Promise<ImageDimensions>
}

export function PodcastColumnsSettings({ session, probeCover }: PodcastColumnsSettingsProps) {
  const canEdit = session.roles.includes('podcast_admin')
  const [columns, setColumns] = useState<PodcastColumn[]>([])
  const [categoryGroups, setCategoryGroups] = useState<CategoryGroup[]>([])
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [editing, setEditing] = useState<PodcastColumn | null>(null)
  const [copiedCode, setCopiedCode] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    Promise.all([fetchColumns(session), fetchCategories(session)])
      .then(([columnList, categoryTable]) => {
        if (!cancelled) {
          setColumns(columnList.items)
          setCategoryGroups(categoryTable.categories)
          setLoadError(null)
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setLoadError(error instanceof Error ? error.message : '栏目加载失败。')
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false)
        }
      })
    return () => {
      cancelled = true
    }
  }, [session])

  const loadAudit = useCallback(
    (code: string) => fetchAudit(session, code),
    [session],
  )

  const handleSave = useCallback(
    async (code: string, payload: ColumnPatchPayload): Promise<ColumnUpdate> => {
      const updated = await patchColumn(session, code, payload)
      setColumns((current) =>
        current.map((item) => (item.code === updated.code ? updated : item)),
      )
      return updated
    },
    [session],
  )

  const handleUploadCover = useCallback(
    async (code: string, file: File): Promise<ColumnUpdate> => {
      const updated = await uploadCover(session, code, file)
      setColumns((current) =>
        current.map((item) => (item.code === updated.code ? updated : item)),
      )
      return updated
    },
    [session],
  )

  async function handleCopy(column: PodcastColumn) {
    try {
      if (!navigator.clipboard) {
        throw new Error('clipboard unavailable')
      }
      await navigator.clipboard.writeText(column.feed_url)
      setCopiedCode(column.code)
    } catch {
      setCopiedCode(null)
      setLoadError('复制失败，请手动选中订阅链接复制。')
    }
  }

  if (loading) {
    return (
      <div className="state-panel">
        <Loading text="正在加载栏目…" />
      </div>
    )
  }

  return (
    <section className="settings-page">
      {!canEdit ? (
        <p className="readonly-banner" data-testid="page-readonly">
          当前账号为只读角色：可以查看栏目与订阅链接，修改需要 podcast_admin 权限。
        </p>
      ) : null}
      {loadError ? (
        <p className="load-error" role="alert" data-testid="load-error">
          {loadError}
        </p>
      ) : null}
      {columns.length === 0 ? (
        <div className="state-panel">
          <p>暂无栏目，请先在栏目管理中创建。</p>
        </div>
      ) : (
        <div className="column-grid">
          {columns.map((column) => (
            <ColumnCard
              key={column.code}
              column={column}
              canEdit={canEdit}
              copied={copiedCode === column.code}
              onCopy={() => handleCopy(column)}
              onEdit={() => setEditing(column)}
            />
          ))}
        </div>
      )}
      <div className="page-footer">
        <Tag variant="outline" size="small">
          共 {columns.length} 个栏目
        </Tag>
        <Button variant="text" size="small" onClick={() => window.location.reload()}>
          刷新
        </Button>
      </div>
      {editing ? (
        <ColumnEditDialog
          column={editing}
          categoryGroups={categoryGroups}
          canEdit={canEdit}
          probeCover={probeCover}
          onClose={() => setEditing(null)}
          onSave={handleSave}
          onUploadCover={handleUploadCover}
          loadAudit={loadAudit}
          onUpdated={(updated) => {
            setEditing((current) =>
              current && current.code === updated.code ? updated : current,
            )
          }}
        />
      ) : null}
    </section>
  )
}
