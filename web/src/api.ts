import type {
  AuditList,
  CategoryTable,
  ColumnList,
  ColumnPatchPayload,
  ColumnUpdate,
} from './types'

const API_BASE = ((import.meta.env.VITE_API_BASE as string | undefined) ?? '').replace(/\/+$/, '')
// Only used when the deployment runs the fail-closed IAM stub (IAM_MODE=stub).
const IAM_STUB_TOKEN = (import.meta.env.VITE_IAM_STUB_TOKEN as string | undefined) ?? ''

export interface OperatorSession {
  operatorId: string
  orgId: string
  siteId: string
  roles: string[]
}

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

function sessionHeaders(session: OperatorSession): Record<string, string> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    'X-Operator-Id': session.operatorId,
    'X-Org-Id': session.orgId,
    'X-Site-Id': session.siteId,
    'X-Operator-Roles': session.roles.join(','),
  }
  if (IAM_STUB_TOKEN) {
    headers['X-IAM-Stub-Token'] = IAM_STUB_TOKEN
  }
  return headers
}

async function readJson<T>(response: Response): Promise<T> {
  const text = await response.text()
  let body: unknown = null
  if (text) {
    try {
      body = JSON.parse(text)
    } catch {
      body = text
    }
  }
  if (!response.ok) {
    let message = '请求失败（HTTP ' + response.status + '）'
    const detail = (body as { detail?: unknown } | null)?.detail
    if (typeof detail === 'string') {
      message = detail
    } else if (detail && typeof detail === 'object' && 'message' in detail) {
      message = String((detail as { message: unknown }).message)
    } else if (Array.isArray(detail) && detail.length > 0) {
      const first = detail[0] as { msg?: string }
      message = first.msg ?? message
    }
    throw new ApiError(response.status, message)
  }
  return body as T
}

export async function fetchColumns(session: OperatorSession): Promise<ColumnList> {
  const response = await fetch(API_BASE + '/api/admin/podcast/columns', {
    headers: sessionHeaders(session),
  })
  return readJson<ColumnList>(response)
}

export async function fetchCategories(session: OperatorSession): Promise<CategoryTable> {
  const response = await fetch(API_BASE + '/api/admin/podcast/categories', {
    headers: sessionHeaders(session),
  })
  return readJson<CategoryTable>(response)
}

export async function fetchAudit(
  session: OperatorSession,
  code: string,
): Promise<AuditList> {
  const response = await fetch(
    API_BASE + '/api/admin/podcast/columns/' + encodeURIComponent(code) + '/audit',
    { headers: sessionHeaders(session) },
  )
  return readJson<AuditList>(response)
}

export async function patchColumn(
  session: OperatorSession,
  code: string,
  payload: ColumnPatchPayload,
): Promise<ColumnUpdate> {
  const response = await fetch(
    API_BASE + '/api/admin/podcast/columns/' + encodeURIComponent(code),
    {
      method: 'PATCH',
      headers: sessionHeaders(session),
      body: JSON.stringify(payload),
    },
  )
  return readJson<ColumnUpdate>(response)
}

export async function uploadCover(
  session: OperatorSession,
  code: string,
  file: File,
): Promise<ColumnUpdate> {
  const form = new FormData()
  form.append('file', file)
  const headers = sessionHeaders(session)
  delete headers['Content-Type']
  const response = await fetch(
    API_BASE + '/api/admin/podcast/columns/' + encodeURIComponent(code) + '/cover',
    { method: 'POST', headers, body: form },
  )
  return readJson<ColumnUpdate>(response)
}
