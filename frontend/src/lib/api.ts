// The only file that knows where the data comes from. The panels just call `api`.
import { sampleApi } from './sampleApi'
import type { Chat, Decisions, NewResearch, OutputKind, Research, Settings, StepPart, Summary } from './types'

export type Api = {
  getSettings(): Promise<Settings>
  listResearches(): Promise<Summary[]> // newest change first
  createResearch(research: NewResearch): Promise<Research>
  renameResearch(id: string, name: string): Promise<Research>
  deleteResearch(id: string): Promise<void>
  getResearch(id: string): Promise<Research>
  useExample(id: string): Promise<Research>
  uploadDocuments(id: string, files: File[]): Promise<Research>
  removeDocument(id: string, docId: string): Promise<Research> // only one that no review has used
  start(id: string, maySendNames: boolean, withoutReport: boolean): Promise<Research> // yes to names is needed if they are not hidden
  searchReports(id: string, company: string): Promise<Research>
  addReport(id: string, url: string): Promise<Research> // one that the search found
  getStep(id: string, number: number): Promise<StepPart[]> // the first step is 1
  saveDecisions(id: string, decisions: Decisions): Promise<void> // the answers so far
  sendDecisions(id: string, decisions: Decisions): Promise<Research> // all of them, to write the report
  makeFile(id: string, kind: OutputKind): Promise<Research>
  saveEdit(id: string, number: number, fileName: string, content: Blob): Promise<Research> // number: its place in files
  undoEdit(id: string, number: number, fileName: string): Promise<Research> // back to the file that code made
  chooseDesign(id: string, design: string): Promise<Research> // makes the files again, which takes some seconds
  getChat(id: string): Promise<Chat>
  sendMessage(id: string, text: string, maySendNames: boolean): Promise<Chat> // comes back with the answer
  approveCard(id: string, number: number, maySendNames: boolean): Promise<Chat> // the card of that message
  cancelCard(id: string, number: number): Promise<Chat>
  documentUrl(id: string, docId: string): string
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
  if (response.status === 204) return undefined as T // done, with nothing to say
  if (response.ok) return response.json()

  // The server explains a problem in "detail". Next.js answers without it if the server is off.
  const body = await response.json().catch(() => null)
  if (typeof body?.detail === 'string') throw new ServerError(body.detail, response.status)
  throw new ServerError('The agent server does not answer. Is it running?', response.status)
}

function send<T>(method: 'POST' | 'PUT' | 'PATCH', path: string, body: unknown): Promise<T> {
  return request<T>(path, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

const MAX_UPLOAD = 190_000_000 // bytes at once. next.config.ts stops at 200 MB

const liveApi: Api = {
  getSettings: () => request('/settings'),
  listResearches: () => request('/researches'),
  createResearch: (research) => send('POST', '/researches', research),
  renameResearch: (id, name) => send('PATCH', `/researches/${id}`, { name }),
  deleteResearch: (id) => request(`/researches/${id}`, { method: 'DELETE' }),
  getResearch: (id) => request(`/researches/${id}`),
  useExample: (id) => send('POST', `/researches/${id}/example`, {}),

  async uploadDocuments(id, files) {
    if (files.reduce((total, file) => total + file.size, 0) > MAX_UPLOAD) {
      throw new Error('These files are too large to add at once. Add them in smaller groups.')
    }
    const form = new FormData()
    for (const file of files) form.append('files', file)
    return request(`/researches/${id}/documents`, { method: 'POST', body: form })
  },

  removeDocument: (id, docId) =>
    request(`/researches/${id}/documents/${encodeURIComponent(docId)}`, { method: 'DELETE' }),
  start: (id, maySendNames, withoutReport) =>
    send('POST', `/researches/${id}/start`, { may_send_names: maySendNames, without_report: withoutReport }),
  searchReports: (id, company) => send('POST', `/researches/${id}/reports/search`, { company }),
  addReport: (id, url) => send('POST', `/researches/${id}/reports/add`, { url }),
  getStep: (id, number) => request(`/researches/${id}/steps/${number}`),
  saveDecisions: (id, decisions) => send('PUT', `/researches/${id}/decisions`, { decisions }),
  sendDecisions: (id, decisions) => send('POST', `/researches/${id}/decisions`, { decisions }),
  makeFile: (id, kind) => send('POST', `/researches/${id}/files`, { kind }),

  async saveEdit(id, number, fileName, content) {
    const form = new FormData()
    form.append('name', fileName)
    form.append('file', content, fileName)
    return request(`/researches/${id}/files/${number}`, { method: 'PUT', body: form })
  },

  undoEdit: (id, number, fileName) =>
    request(`/researches/${id}/files/${number}/edit?name=${encodeURIComponent(fileName)}`, { method: 'DELETE' }),

  chooseDesign: (id, design) => send('POST', `/researches/${id}/design`, { design }),
  getChat: (id) => request(`/researches/${id}/chat`),
  sendMessage: (id, text, maySendNames) => send('POST', `/researches/${id}/chat`, { text, may_send_names: maySendNames }),
  approveCard: (id, number, maySendNames) =>
    send('POST', `/researches/${id}/chat/${number}/approve`, { may_send_names: maySendNames }),
  cancelCard: (id, number) => send('POST', `/researches/${id}/chat/${number}/cancel`, {}),
  documentUrl: (id, docId) => `/api/researches/${id}/documents/${encodeURIComponent(docId)}`,
}

/** True if this research was deleted, so asking again is no use. */
export function isGone(problem: unknown): boolean {
  return problem instanceof ServerError && problem.status === 404
}

// `npm run dev:sample` replays a saved run, for work on the screens without Python.
export const api: Api = process.env.NEXT_PUBLIC_SAMPLE === '1' ? sampleApi : liveApi

export function message(problem: unknown): string {
  return problem instanceof Error ? problem.message : 'Something went wrong.'
}
