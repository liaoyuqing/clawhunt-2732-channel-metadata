import { Button, Tag } from 'tdesign-react'
import {
  DISTRIBUTION_CHANNEL_LABELS,
  type PodcastColumn,
} from '../types'

export interface ColumnCardProps {
  column: PodcastColumn
  canEdit: boolean
  copied: boolean
  onCopy: () => void
  onEdit: () => void
}

export function ColumnCard({ column, canEdit, copied, onCopy, onEdit }: ColumnCardProps) {
  const category = column.feed_category.subcategory
    ? column.feed_category.primary + ' / ' + column.feed_category.subcategory
    : column.feed_category.primary
  return (
    <article className="column-card" data-testid={'column-card-' + column.code}>
      <header className="card-header">
        <div className="card-cover">
          {column.feed_image_url ? (
            <img src={column.feed_image_url} alt={column.name + ' 封面'} />
          ) : (
            <span>{column.name.slice(0, 1)}</span>
          )}
        </div>
        <div className="card-title">
          <h2>{column.name}</h2>
          <p className="card-code">{column.code}</p>
          <div className="card-tags">
            <Tag size="small" variant="outline">
              {column.status === 'published' ? '已发布' : '草稿'}
            </Tag>
            <Tag size="small" variant="light">
              {category}
            </Tag>
          </div>
        </div>
      </header>
      <dl className="card-meta">
        <dt>联系人</dt>
        <dd>
          <Tag
            size="small"
            theme={column.feed_owner_contact_configured ? 'success' : 'default'}
          >
            {column.feed_owner_contact_configured ? '已配置' : '未配置'}
          </Tag>
        </dd>
        <dt>默认分发</dt>
        <dd>
          {column.default_distribution_channels
            .map((channel) => DISTRIBUTION_CHANNEL_LABELS[channel] ?? channel)
            .join('、')}
        </dd>
        <dt>最近修改</dt>
        <dd>{column.updated_by ?? '—'}</dd>
      </dl>
      <label className="feed-link">
        <span>订阅链接</span>
        <input
          readOnly
          value={column.feed_url}
          data-testid={'feed-url-' + column.code}
          onFocus={(event) => event.currentTarget.select()}
        />
      </label>
      <div className="card-actions">
        <Button size="small" variant="outline" onClick={onCopy}>
          {copied ? '已复制' : '复制链接'}
        </Button>
        {canEdit ? (
          <Button size="small" theme="primary" onClick={onEdit}>
            编辑元数据
          </Button>
        ) : null}
      </div>
    </article>
  )
}
