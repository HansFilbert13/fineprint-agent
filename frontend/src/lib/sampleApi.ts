// Replays one saved run of the example company, so screens can be built without
// Python and without a model. Start it with `npm run dev:sample`.
import type { Api } from './api'
import sample from './sample_run.json'
import type {
  Claim, Decisions, DocumentInfo, Finding, NewResearch, OutputFile, OutputKind, Ratio, Research, Step, StepPart,
} from './types'

const REVIEW_AFTER = 8000 // milliseconds. The real agent takes about a minute
const WRITE_FOR = 4000
const KEY = 'fineprint-sample' // the browser forgets it when the tab is closed

const claims = sample.claims as Claim[]
const findings = sample.findings as Finding[]
const ratios = sample.ratios as Ratio[]
const beforeReview = sample.activity_before_review as Step[]
const afterReview = sample.activity_after_review as Step[]

/** The saved files hold every claim, so their names say so. There is one of each for every design. */
function file(kind: OutputKind, design: string): OutputFile {
  const [name, ending] = kind === 'memo' ? ['Credit memo', 'docx'] : ['Slides', 'pptx']
  const fileName = `${design}-${kind}.${ending}`
  return { kind, name: `${name} (with every claim)`, is_edited: false, file_name: fileName, url: `/sample/${fileName}` }
}

/** What a person did. Everything else comes from the saved run and the time that passed. */
type Saved = NewResearch & {
  id: string
  createdAt: number
  updatedAt: number
  hasFiles: boolean
  startedAt: number
  decidedAt: number
  decisions: Decisions
}

function load(): Saved[] {
  return JSON.parse(sessionStorage.getItem(KEY) ?? '[]')
}

function find(id: string): Saved {
  const found = load().find((saved) => saved.id === id)
  if (!found) throw new Error('This research does not exist any more.')
  return found
}

function change(id: string, changes: Partial<Saved>): Research {
  const saved = { ...find(id), updatedAt: Date.now(), ...changes }
  sessionStorage.setItem(KEY, JSON.stringify(load().map((other) => (other.id === id ? saved : other))))
  return show(saved)
}

/** The first part of the list, growing as time passes. */
function doneSoFar(steps: Step[], since: number, duration: number): Step[] {
  const share = Math.min(1, (Date.now() - since) / duration)
  return steps.slice(0, Math.max(1, Math.floor(steps.length * share)))
}

function show(saved: Saved): Research {
  const research: Research = {
    id: saved.id,
    name: saved.name,
    agent: saved.agent,
    status: 'not_started',
    created_at: new Date(saved.createdAt).toISOString(),
    updated_at: new Date(saved.updatedAt).toISOString(),
    outputs: saved.outputs,
    design: saved.design,
    is_example: saved.hasFiles,
    chat_allowed: false,
    documents: saved.hasFiles ? (sample.documents as DocumentInfo[]) : [],
    titles: {},
    ignored: {},
    activity: [],
    claims: [],
    decisions: saved.decisions,
    findings: [],
    passed: {},
    not_checked: {},
    measures: {},
    ratios: [],
    files: [],
    error: null,
    borrower: '',
    reports: null,
    web_files: {},
    new_files: [],
    rerun_error: null,
  }
  if (!saved.startedAt) return research
  if (!saved.decidedAt) {
    const activity = doneSoFar(beforeReview, saved.startedAt, REVIEW_AFTER)
    if (Date.now() - saved.startedAt < REVIEW_AFTER) return { ...research, activity, status: 'running' }
    const { passed, not_checked, measures } = sample
    return { ...research, activity, status: 'waiting_for_review', claims, passed, not_checked, measures, ratios }
  }

  const activity = [...beforeReview, ...doneSoFar(afterReview, saved.decidedAt, WRITE_FOR)]
  if (Date.now() - saved.decidedAt < WRITE_FOR) return { ...research, activity, claims, status: 'writing' }

  // The real agent does the same: a removed claim is listed, never lost.
  const removed = claims.filter((claim) => saved.decisions[claim.claim_id] === 'rejected')
  const removedIds = new Set(removed.map((claim) => `f-${claim.claim_id}`))
  const notes = removed.map((claim) => [claim.claim_id, `removed by the reviewer: ${claim.text}`])
  return {
    ...research,
    activity,
    claims,
    status: 'done',
    findings: findings.filter((finding) => !removedIds.has(finding.finding_id)),
    passed: sample.passed,
    not_checked: { ...sample.not_checked, ...Object.fromEntries(notes) },
    measures: sample.measures,
    ratios,
    files: saved.outputs.map((kind) => file(kind, saved.design)),
  }
}

export const sampleApi: Api = {
  async getSettings() {
    return { model: 'Saved run', sends_to: null, practice: true, uses_web: false }
  },

  async listResearches() {
    return load()
      .sort((a, b) => b.updatedAt - a.updatedAt)
      .map(show)
      .map((research) => ({
        ...research,
        file_count: research.documents.length,
        finding_count: research.findings.length,
      }))
  },

  async createResearch(research) {
    const now = Date.now()
    const saved: Saved = {
      ...research,
      name: research.name.trim() || 'Untitled research',
      id: String(now),
      createdAt: now,
      updatedAt: now,
      hasFiles: false,
      startedAt: 0,
      decidedAt: 0,
      decisions: {},
    }
    sessionStorage.setItem(KEY, JSON.stringify([...load(), saved]))
    return show(saved)
  },

  renameResearch: async (id, name) => change(id, { name: name.trim() || 'Untitled research' }),

  async deleteResearch(id) {
    sessionStorage.setItem(KEY, JSON.stringify(load().filter((saved) => saved.id !== id)))
  },

  getResearch: async (id) => show(find(id)),
  useExample: async (id) => change(id, { hasFiles: true }),

  // A saved run must never be shown as the result for somebody's own files.
  async uploadDocuments() {
    throw new Error('Your own files need the agent server. Use the example company for now.')
  },

  async removeDocument() {
    throw new Error('The files of the example company cannot be removed.')
  },

  start: async (id) => change(id, { startedAt: Date.now() }),

  async searchReports() {
    throw new Error('A web search needs the agent server.')
  },

  async addReport() {
    throw new Error('A web search needs the agent server.')
  },

  // Its own file, because the requests are long and few people open them.
  async getStep(_id, number) {
    const response = await fetch('/sample/steps.json')
    if (!response.ok) throw new Error('The details could not be loaded.')
    const steps: StepPart[][] = await response.json()
    return steps[number - 1]
  },

  async saveDecisions(id, decisions) {
    change(id, { decisions })
  },

  sendDecisions: async (id, decisions) => change(id, { decisions, decidedAt: Date.now() }),
  makeFile: async (id, kind) => change(id, { outputs: [...find(id).outputs, kind] }),

  async saveEdit() {
    throw new Error('Saving a file needs the agent server.')
  },

  async undoEdit() {
    throw new Error('Saving a file needs the agent server.')
  },

  chooseDesign: async (id, design) => change(id, { design }),

  getChat: async (id) => ({ messages: [], research: show(find(id)) }),

  async sendMessage() {
    throw new Error('The chat needs the agent server.')
  },

  async approveCard() {
    throw new Error('The chat needs the agent server.')
  },

  async cancelCard() {
    throw new Error('The chat needs the agent server.')
  },

  documentUrl(_id, docId) {
    return `/sample/${encodeURIComponent(docId)}`
  },
}
