import { useEffect, useState } from 'react'
import { Button, Checkbox, Dialog, Input, Select, Switch, Tag, Textarea } from 'tdesign-react'
import { AuditTrail } from './AuditTrail'
import { CoverUploader } from './CoverUploader'
import type { ImageDimensions } from '../utils/coverValidation'
import {
  DISTRIBUTION_CHANNEL_LABELS,
  type AuditList,
  type CategoryGroup,
  type ColumnPatchPayload,
  type ColumnUpdate,
  type DistributionChannel,
  type PodcastColumn,
} from '../types'

const CheckboxGroup = Checkbox.Group

export interface ColumnEditDialogProps {
  column: PodcastColumn
  categoryGroups: CategoryGroup[]
  canEdit: boolean
  probeCover?: (file: File) => Promise<ImageDimensions>
  onClose: () => void
  onSave: (code: string, payload: ColumnPatchPayload) => Promise<ColumnUpdate>
  onUploadCover: (code: string, file: File) => Promise<ColumnUpdate>
  loadAudit: (code: string) => Promise<AuditList>
  onUpdated: (updated: ColumnUpdate) => void
}

export function ColumnEditDialog({
  column,
  categoryGroups,
  canEdit,
  probeCover,
  onClose,
  onSave,
  onUploadCover,
  loadAudit,
  onUpdated,
}: ColumnEditDialogProps) {
  const [title, setTitle] = useState(column.feed_title ?? '')
  const [description, setDescription] = useState(column.feed_description ?? '')
  const [author, setAuthor] = useState(column.feed_author ?? '')
  const [ownerName, setOwnerName] = useState(column.feed_owner_name ?? '')
  const [primary, setPrimary] = useState(column.feed_category.primary)
  const [subcategory, setSubcategory] = useState(column.feed_category.subcategory ?? '')
  const [explicit, setExplicit] = useState(column.feed_explicit)
  const [copyright, setCopyright] = useState(column.feed_copyright ?? '')
  const [channels, setChannels] = useState<DistributionChannel[]>(
    column.default_distribution_channels,
  )
  const [coverUrl, setCoverUrl] = useState<string | null>(column.feed_image_url)
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)
  const [auditId, setAuditId] = useState<string | null>(null)
  const [auditEntries, setAuditEntries] = useState<AuditList['items']>([])
  const [auditLoading, setAuditLoading] = useState(true)

  useEffect(() => {
    let cancelled = false
    setAuditLoading(true)
    loadAudit(column.code)
      .then((result) => {
        if (!cancelled) {
          setAuditEntries(result.items)
        }
      })
      .catch(() => {
        if (!cancelled) {
          setAuditEntries([])
        }
      })
      .finally(() => {
        if (!cancelled) {
          setAuditLoading(false)
        }
      })
    return () => {
      cancelled = true
    }
  }, [column.code, loadAudit])

  const primaryOptions = categoryGroups.map((group) => ({
    label: group.primary,
    value: group.primary,
  }))
  const subcategoryOptions = (
    categoryGroups.find((group) => group.primary === primary)?.subcategories ?? []
  ).map((name) => ({ label: name, value: name }))
  const channelOptions = (
    Object.keys(DISTRIBUTION_CHANNEL_LABELS) as DistributionChannel[]
  ).map((channel) => ({
    label: DISTRIBUTION_CHANNEL_LABELS[channel],
    value: channel,
  }))

  async function refreshAudit() {
    setAuditLoading(true)
    try {
      const result = await loadAudit(column.code)
      setAuditEntries(result.items)
    } finally {
      setAuditLoading(false)
    }
  }

  async function handleSave() {
    setSaving(true)
    setSaveError(null)
    try {
      const payload: ColumnPatchPayload = {
        feed_title: title.trim() === '' ? null : title.trim(),
        feed_description: description === '' ? null : description,
        feed_author: author.trim() === '' ? null : author.trim(),
        feed_owner_name: ownerName.trim() === '' ? null : ownerName.trim(),
        feed_category: {
          primary,
          subcategory: subcategory === '' ? null : subcategory,
        },
        feed_explicit: explicit,
        feed_copyright: copyright.trim() === '' ? null : copyright.trim(),
        default_distribution_channels: channels,
      }
      const updated = await onSave(column.code, payload)
      setAuditId(updated.audit_id)
      onUpdated(updated)
      await refreshAudit()
    } catch (error) {
      setSaveError(error instanceof Error ? error.message : '保存失败，请稍后重试。')
    } finally {
      setSaving(false)
    }
  }

  async function handleCoverUpload(file: File) {
    const updated = await onUploadCover(column.code, file)
    setCoverUrl(updated.feed_image_url)
    setAuditId(updated.audit_id)
    onUpdated(updated)
    await refreshAudit()
  }

  return (
    <Dialog
      visible
      header={'编辑栏目：' + column.name}
      width={760}
      onClose={onClose}
      footer={
        <div className="dialog-footer">
          <Button variant="outline" onClick={onClose}>
            关闭
          </Button>
          {canEdit ? (
            <Button theme="primary" loading={saving} onClick={handleSave}>
              保存
            </Button>
          ) : null}
        </div>
      }
    >
      <div className="edit-body">
        {!canEdit ? (
          <p className="readonly-banner" data-testid="readonly-banner">
            当前账号没有 podcast_admin 角色，只能查看，无法保存修改。
          </p>
        ) : null}
        <div className="field-grid">
          <label className="field">
            <span>Feed 标题</span>
            <Input
              value={title}
              maxlength={255}
              disabled={!canEdit}
              data-testid="field-title"
              onChange={(value) => setTitle(String(value))}
            />
          </label>
          <label className="field">
            <span>作者</span>
            <Input
              value={author}
              maxlength={255}
              disabled={!canEdit}
              data-testid="field-author"
              onChange={(value) => setAuthor(String(value))}
            />
          </label>
          <label className="field field-wide">
            <span>Feed 描述（最多 4000 字）</span>
            <Textarea
              value={description}
              maxlength={4000}
              autosize={{ minRows: 3, maxRows: 6 }}
              disabled={!canEdit}
              data-testid="field-description"
              onChange={(value) => setDescription(String(value))}
            />
            <small className="field-hint">{description.length} / 4000</small>
          </label>
          <label className="field">
            <span>所有者名称</span>
            <Input
              value={ownerName}
              maxlength={255}
              disabled={!canEdit}
              data-testid="field-owner-name"
              onChange={(value) => setOwnerName(String(value))}
            />
          </label>
          <div className="field">
            <span>所有者联系方式</span>
            <div className="owner-contact">
              <Tag
                size="small"
                theme={column.feed_owner_contact_configured ? 'success' : 'default'}
              >
                {column.feed_owner_contact_configured ? '已配置' : '未配置'}
              </Tag>
              <small>可按栏目覆盖；未设置时沿用部署默认值，页面只显示配置状态。</small>
            </div>
          </div>
          <label className="field">
            <span>主分类</span>
            <Select
              value={primary}
              options={primaryOptions}
              disabled={!canEdit}
              filterable
              data-testid="field-category-primary"
              onChange={(value) => {
                setPrimary(String(value))
                setSubcategory('')
              }}
            />
          </label>
          <label className="field">
            <span>子分类</span>
            <Select
              value={subcategory}
              options={subcategoryOptions}
              disabled={!canEdit}
              clearable
              data-testid="field-category-subcategory"
              onChange={(value) => setSubcategory(String(value ?? ''))}
            />
          </label>
          <label className="field">
            <span>版权声明</span>
            <Input
              value={copyright}
              maxlength={255}
              disabled={!canEdit}
              data-testid="field-copyright"
              onChange={(value) => setCopyright(String(value))}
            />
          </label>
          <div className="field">
            <span>含露骨内容</span>
            <div className="switch-row">
              <Switch
                value={explicit}
                disabled={!canEdit}
                data-testid="field-explicit"
                onChange={(value) => setExplicit(Boolean(value))}
              />
              <small>Apple Podcasts 的 explicit 标记。</small>
            </div>
          </div>
          <div className="field field-wide">
            <span>默认分发渠道</span>
            <CheckboxGroup
              value={channels}
              options={channelOptions}
              disabled={!canEdit}
              onChange={(value) => setChannels(value as DistributionChannel[])}
            />
          </div>
          <div className="field field-wide">
            <span>封面（正方形，边长 1400–3000 像素）</span>
            <CoverUploader
              disabled={!canEdit}
              currentImageUrl={coverUrl}
              probe={probeCover}
              upload={handleCoverUpload}
            />
          </div>
        </div>
        {saveError ? (
          <p className="save-error" role="alert" data-testid="save-error">
            {saveError}
          </p>
        ) : null}
        {auditId ? (
          <p className="audit-receipt" data-testid="audit-receipt">
            已写入审计日志，记录编号：{auditId}
          </p>
        ) : null}
        <AuditTrail entries={auditEntries} loading={auditLoading} />
      </div>
    </Dialog>
  )
}
