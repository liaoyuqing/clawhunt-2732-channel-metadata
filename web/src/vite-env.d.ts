/// <reference types="vite/client" />

import type { OperatorSession } from './api'

declare global {
  interface Window {
    /** Injected by the workbench shell after S2-IAM resolves the session. */
    __PODCAST_SESSION__?: OperatorSession
  }
}

export {}
