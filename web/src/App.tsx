import { Tag } from 'tdesign-react'
import type { OperatorSession } from './api'
import { PodcastColumnsSettings } from './pages/PodcastColumnsSettings'

const DEMO_SESSION: OperatorSession = {
  operatorId: 'demo-admin',
  orgId: '0b6f7c2e-3a41-4d58-9c1e-6f2a8d4b7e10',
  siteId: '3d2c1b0a-9f8e-4d7c-b6a5-142536475869',
  roles: ['podcast_admin'],
}

function resolveSession(): OperatorSession {
  if (window.__PODCAST_SESSION__) {
    return window.__PODCAST_SESSION__
  }
  return DEMO_SESSION
}

export function App() {
  const session = resolveSession()
  const canEdit = session.roles.includes('podcast_admin')
  return (
    <div className="app-shell">
      <header className="app-header">
        <div>
          <h1>栏目与频道元数据设置</h1>
          <p>维护每个播客栏目的 Apple Podcasts 订阅源信息与默认分发渠道。</p>
        </div>
        <Tag theme={canEdit ? 'success' : 'default'} variant="light">
          {canEdit ? '可编辑' : '只读'}
        </Tag>
      </header>
      <main>
        <PodcastColumnsSettings session={session} />
      </main>
    </div>
  )
}
