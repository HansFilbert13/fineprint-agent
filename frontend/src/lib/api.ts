// The only file that knows where the data comes from. The panels just call `api`.
import { sampleApi } from './sampleApi'
import type { Answer, Case, Decisions, Run, Settings, StepPart } from './types'

export type Api = {
  getSettings(): Promise<Settings>
  openExample(): Promise<Case>
  uploadDocuments(files: File[], caseId?: string): Promise<Case> // without caseId: a new case
  startRun(caseId: string, isMadeUp: boolean): Promise<Run>
  getRun(runId: string): Promise<Run>
  getStep(runId: string, number: number): Promise<StepPart[]> // the first step is 1
  sendDecisions(runId: string, decisions: Decisions): Promise<Run>
  ask(runId: string, question: string): Promise<Answer>
  documentUrl(caseId: string, docId: string): string
}

class ServerError extends Error {
  status: number

  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

/** Every path starts with /api. next.config.ts passes those on to the Python server. */
async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, options)
  if (response.ok) return response.json()

  // The server explains a problem in "detail". Next.js answers without it if the server is off.
  const body = await response.json().catch(() => null)
  if (typeof body?.detail === 'string') throw new ServerError(body.detail, response.status)
  throw new ServerError('The agent server does not answer. Is it running?', response.status)
}

function post<T>(path: string, body: unknown): Promise<T> {
  return request<T>(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

const MAX_UPLOAD = 190_000_000 // bytes at once. next.config.ts stops at 200 MB

const liveApi: Api = {
  getSettings: () => request('/settings'),
  openExample: () => post('/cases/example', {}),

  async uploadDocuments(files, caseId) {
    if (files.reduce((total, file) => total + file.size, 0) > MAX_UPLOAD) {
      throw new Error('These files are too large to add at once. Add them in smaller groups.')
    }
    const form = new FormData()
    for (const file of files) form.append('files', file)
    return request(caseId ? `/cases?case_id=${caseId}` : '/cases', { method: 'POST', body: form })
  },

  startRun: (caseId, isMadeUp) => post('/runs', { case_id: caseId, is_made_up: isMadeUp }),
  getRun: (runId) => request(`/runs/${runId}`),
  getStep: (runId, number) => request(`/runs/${runId}/steps/${number}`),
  sendDecisions: (runId, decisions) => post(`/runs/${runId}/decisions`, { decisions }),
  ask: (runId, question) => post(`/runs/${runId}/questions`, { question }),
  documentUrl: (caseId, docId) => `/api/cases/${caseId}/documents/${encodeURIComponent(docId)}`,
}

/** True if the server has forgotten this run, so asking again is no use. */
export function isGone(problem: unknown): boolean {
  return problem instanceof ServerError && problem.status === 404
}

// `npm run dev:sample` replays a saved run, for work on the screens without Python.
export const api: Api = process.env.NEXT_PUBLIC_SAMPLE === '1' ? sampleApi : liveApi
