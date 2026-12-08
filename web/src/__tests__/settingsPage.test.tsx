import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import * as api from '../api'
import type { OperatorSession } from '../api'
import { PodcastColumnsSettings } from '../pages/PodcastColumnsSettings'
import type { AuditEntry, PodcastColumn } from '../types'

vi.mock('../api', () => ({
  ApiError: class ApiError extends Error {
    readonly status: number

    constructor(status: number, message: string) {
      super(message)
      this.status = status
    }
  },
  fetchColumns: vi.fn(),
  fetchCategories: vi.fn(),
  fetchAudit: vi.fn(),
  patchColumn: vi.fn(),
  uploadCover: vi.fn(),
}))

const adminSession: OperatorSession = {
  operatorId: 'admin-1',
  orgId: 'org-1',
  siteId: 'site-1',
  roles: ['podcast_admin'],
}

const editorSession: OperatorSession = {
  operatorId: 'editor-1',
  orgId: 'org-1',
  siteId: 'site-1',
  roles: ['podcast_editor'],
}

const column: PodcastColumn = {
  id: 'col-1',
  org_id: 'org-1',
  site_id: 'site-1',
  code: 'founder-voice',
  name: '创始人会客厅',
  summary: null,
  status: 'published',
  feed_title: '创始人会客厅',
  feed_description: '虚构的创业访谈节目。',
  feed_author: '虚构工作室',
  feed_owner_name: '虚构工作室',
  feed_owner_contact_configured: true,
  feed_category: { primary: 'Business', subcategory: 'Entrepreneurship' },
  feed_explicit: false,
  feed_copyright: '© 2027 虚构工作室',
  feed_image_key: 'covers/founder-voice.png',
  feed_image_url: '/media/covers/founder-voice.png',
  default_distribution_channels: ['apple_podcasts', 'spotify'],
  feed_url: 'https://feeds.example.com/podcast/org-1/columns/founder-voice.xml',
  updated_at: '2027-01-05T10:00:00Z',
  updated_by: 'admin-1',
  last_audit_id: null,
}

const previousAudit: AuditEntry = {
  id: 'audit-old',
  column_code: 'founder-voice',
  actor_id: 'admin-0',
  actor_roles: 'podcast_admin',
  action: 'update_feed_metadata',
  changed_fields: { feed_title: { from: '旧标题', to: '创始人会客厅' } },
  request_id: null,
  feed_rebuild_job_id: 'job-old',
  created_at: '2027-01-04T09:00:00Z',
}

const updatedColumn: PodcastColumn & { audit_id: string; feed_rebuild_job_id: string } = {
  ...column,
  feed_title: '新标题',
  audit_id: 'audit-new',
  feed_rebuild_job_id: 'job-new',
}

let writeText: ReturnType<typeof vi.fn>

beforeEach(() => {
  vi.clearAllMocks()
  writeText = vi.fn().mockResolvedValue(undefined)
  Object.defineProperty(navigator, 'clipboard', {
    configurable: true,
    value: { writeText },
  })
  vi.mocked(api.fetchColumns).mockResolvedValue({ items: [column], total: 1 })
  vi.mocked(api.fetchCategories).mockResolvedValue({
    categories: [
      { primary: 'Business', subcategories: ['Entrepreneurship', 'Management'] },
      { primary: 'Technology', subcategories: ['Software How-To'] },
    ],
    default_primary: 'Business',
    default_subcategory: 'Entrepreneurship',
  })
  vi.mocked(api.fetchAudit).mockResolvedValue({ items: [previousAudit], total: 1 })
  vi.mocked(api.patchColumn).mockResolvedValue(updatedColumn)
  vi.mocked(api.uploadCover).mockResolvedValue(updatedColumn)
})

describe('PodcastColumnsSettings', () => {
  it('renders the column card with its feed link and copies it', async () => {
    render(<PodcastColumnsSettings session={adminSession} />)

    expect(await screen.findByText('创始人会客厅')).toBeInTheDocument()
    expect(screen.getByTestId('feed-url-founder-voice')).toHaveValue(column.feed_url)
    expect(screen.getByText('Business / Entrepreneurship')).toBeInTheDocument()
    expect(screen.getByText('已配置')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: '复制链接' }))

    expect(writeText).toHaveBeenCalledWith(column.feed_url)
    expect(await screen.findByRole('button', { name: '已复制' })).toBeInTheDocument()
  })

  it('hides every edit affordance for an operator without podcast_admin', async () => {
    render(<PodcastColumnsSettings session={editorSession} />)

    expect(await screen.findByText('创始人会客厅')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: '编辑元数据' })).toBeNull()
    expect(screen.getByTestId('page-readonly')).toBeInTheDocument()
    expect(api.patchColumn).not.toHaveBeenCalled()
  })

  it('patches only whitelisted fields and surfaces the audit receipt', async () => {
    render(<PodcastColumnsSettings session={adminSession} />)

    await userEvent.click(await screen.findByRole('button', { name: '编辑元数据' }))

    const titleInput = screen.getByLabelText('Feed 标题') as HTMLInputElement
    fireEvent.change(titleInput, { target: { value: '新标题' } })

    await userEvent.click(screen.getByRole('button', { name: '保存' }))

    await waitFor(() => expect(api.patchColumn).toHaveBeenCalledTimes(1))
    const [sessionArg, codeArg, payload] = vi.mocked(api.patchColumn).mock.calls[0]
    expect(sessionArg).toEqual(adminSession)
    expect(codeArg).toBe('founder-voice')
    expect(payload.feed_title).toBe('新标题')
    expect(payload.feed_category).toEqual({
      primary: 'Business',
      subcategory: 'Entrepreneurship',
    })
    expect(payload.default_distribution_channels).toEqual(['apple_podcasts', 'spotify'])
    expect(payload).not.toHaveProperty('feed_owner_contact')

    expect(await screen.findByTestId('audit-receipt')).toHaveTextContent('audit-new')
    const auditList = screen.getByTestId('audit-list')
    expect(within(auditList).getByText('admin-0')).toBeInTheDocument()
    expect(within(auditList).getByText(/feed_title/)).toBeInTheDocument()
  })

  it('shows the API error and keeps the dialog open when the patch is rejected', async () => {
    const { ApiError } = await import('../api')
    vi.mocked(api.patchColumn).mockRejectedValue(
      new (ApiError as unknown as new (status: number, message: string) => Error)(
        403,
        '需要 podcast_admin 角色',
      ),
    )
    render(<PodcastColumnsSettings session={adminSession} />)

    await userEvent.click(await screen.findByRole('button', { name: '编辑元数据' }))
    await userEvent.click(screen.getByRole('button', { name: '保存' }))

    expect(await screen.findByTestId('save-error')).toHaveTextContent('需要 podcast_admin 角色')
    expect(screen.queryByTestId('audit-receipt')).toBeNull()
  })
})
