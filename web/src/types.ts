export type DistributionChannel =
  | 'apple_podcasts'
  | 'spotify'
  | 'xiaoyuzhou'
  | 'rss_self_hosted'

export const DISTRIBUTION_CHANNEL_LABELS: Record<DistributionChannel, string> = {
  apple_podcasts: 'Apple Podcasts',
  spotify: 'Spotify',
  xiaoyuzhou: '小宇宙',
  rss_self_hosted: '自建 RSS',
}

export interface FeedCategory {
  primary: string
  subcategory: string | null
}

export interface PodcastColumn {
  id: string
  org_id: string
  site_id: string
  code: string
  name: string
  summary: string | null
  status: string
  feed_title: string | null
  feed_description: string | null
  feed_author: string | null
  feed_owner_name: string | null
  feed_owner_contact_configured: boolean
  feed_category: FeedCategory
  feed_explicit: boolean
  feed_copyright: string | null
  feed_image_key: string | null
  feed_image_url: string | null
  default_distribution_channels: DistributionChannel[]
  feed_url: string
  updated_at: string
  updated_by: string | null
  last_audit_id: string | null
}

export interface ColumnList {
  items: PodcastColumn[]
  total: number
}

export interface CategoryGroup {
  primary: string
  subcategories: string[]
}

export interface CategoryTable {
  categories: CategoryGroup[]
  default_primary: string
  default_subcategory: string
}

export interface ColumnPatchPayload {
  feed_title?: string | null
  feed_description?: string | null
  feed_author?: string | null
  feed_owner_name?: string | null
  feed_category?: FeedCategory
  feed_explicit?: boolean
  feed_copyright?: string | null
  feed_image_key?: string | null
  default_distribution_channels?: DistributionChannel[]
}

export interface ColumnUpdate extends PodcastColumn {
  audit_id: string
  feed_rebuild_job_id: string
  feed_rebuild_mode?: string
  feed_rebuild_dispatched?: boolean
  feed_rebuild_target?: string | null
}

export interface AuditEntry {
  id: string
  column_code: string
  actor_id: string
  actor_roles: string
  action: string
  changed_fields: Record<string, { from: unknown; to: unknown }>
  request_id: string | null
  feed_rebuild_job_id: string | null
  created_at: string
}

export interface AuditList {
  items: AuditEntry[]
  total: number
}
