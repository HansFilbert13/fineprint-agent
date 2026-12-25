// The only file that knows where the data comes from. The panels just call `api`.
//
// For now it replays one saved run, so building screens costs nothing. To connect
// the real agent, replace each function with a fetch to the backend:
//
//   uploadDocuments   POST /api/documents
//   startRun          POST /api/runs
//   getRun            GET  /api/runs/{id}
//   sendDecisions     POST /api/runs/{id}/decisions
//   ask               POST /api/runs/{id}/questions
//   documentUrl       GET  /api/documents/{doc_id}
import sample from './sample_run.json'
import type { Answer, Claim, Decisions, DocumentInfo, Finding, Run } from './types'

const REVIEW_AFTER = 8000 // milliseconds. The real agent takes about a minute
const WRITE_FOR = 4000

const claims = sample.claims as Claim[]
const findings = sample.findings as Finding[]

let startedAt = 0
let decidedAt = 0
let decisions: Decisions = {}

/** The first part of the list, growing as time passes. */
function doneSoFar(steps: string[], since: number, duration: number): string[] {
  const share = Math.min(1, (Date.now() - since) / duration)
  return steps.slice(0, Math.max(1, Math.floor(steps.length * share)))
}

export const api = {
  isSample: true,

  async loadExample(): Promise<DocumentInfo[]> {
    return sample.documents as DocumentInfo[]
  },

  // A saved run must never be shown as the result for somebody's own files.
  async uploadDocuments(_files: File[]): Promise<DocumentInfo[]> {
    throw new Error('Your own files need the live agent, which is not connected yet. Use the example company for now.')
  },

  async startRun(): Promise<string> {
    startedAt = Date.now()
    decidedAt = 0
    decisions = {}
    return sample.run_id
  },

  async getRun(runId: string): Promise<Run> {
    const run: Run = {
      run_id: runId,
      status: 'running',
      activity: doneSoFar(sample.activity_before_review, startedAt, REVIEW_AFTER),
      claims: [],
      findings: [],
      passed: {},
      not_checked: {},
      measures: {},
      files: [],
      error: null,
    }
    if (!decidedAt) {
      return Date.now() - startedAt < REVIEW_AFTER ? run : { ...run, status: 'waiting_for_review', claims }
    }

    const writing = doneSoFar(sample.activity_after_review, decidedAt, WRITE_FOR)
    run.activity = [...sample.activity_before_review, ...writing]
    if (Date.now() - decidedAt < WRITE_FOR) return { ...run, status: 'writing' }

    // The real agent does the same: a removed claim is listed, never lost.
    const removed = claims.filter((claim) => decisions[claim.claim_id] === 'rejected')
    const removedIds = new Set(removed.map((claim) => `f-${claim.claim_id}`))
    const notes = removed.map((claim) => [claim.claim_id, `removed by the reviewer: ${claim.text}`])
    return {
      ...run,
      status: 'done',
      claims,
      findings: findings.filter((finding) => !removedIds.has(finding.finding_id)),
      passed: sample.passed,
      not_checked: { ...sample.not_checked, ...Object.fromEntries(notes) },
      measures: sample.measures,
      files: [
        { kind: 'memo', name: 'Credit memo', url: '/sample/memo.docx' },
        { kind: 'slides', name: 'Slides', url: '/sample/slides.pptx' },
      ],
    }
  },

  async sendDecisions(_runId: string, reviewed: Decisions): Promise<void> {
    decisions = reviewed
    decidedAt = Date.now()
  },

  async ask(_runId: string, _question: string): Promise<Answer> {
    throw new Error('Questions need the live agent, which is not connected yet.')
  },

  documentUrl(docId: string): string {
    return `/sample/${encodeURIComponent(docId)}`
  },
}
