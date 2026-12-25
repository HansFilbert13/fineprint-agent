// Replays one saved run of the example company, so screens can be built without
// Python and without a model. Start it with `npm run dev:sample`.
import type { Api } from './api'
import sample from './sample_run.json'
import type { Claim, Decisions, DocumentInfo, Finding, Run, Step, StepPart } from './types'

const REVIEW_AFTER = 8000 // milliseconds. The real agent takes about a minute
const WRITE_FOR = 4000

const claims = sample.claims as Claim[]
const findings = sample.findings as Finding[]
const beforeReview = sample.activity_before_review as Step[]
const afterReview = sample.activity_after_review as Step[]

let startedAt = 0
let decidedAt = 0
let decisions: Decisions = {}

/** The first part of the list, growing as time passes. */
function doneSoFar(steps: Step[], since: number, duration: number): Step[] {
  const share = Math.min(1, (Date.now() - since) / duration)
  return steps.slice(0, Math.max(1, Math.floor(steps.length * share)))
}

export const sampleApi: Api = {
  async getSettings() {
    return { model: 'Saved run', sends_to: null, practice: true }
  },

  async openExample() {
    return {
      case_id: 'sample',
      is_example: true,
      documents: sample.documents as DocumentInfo[],
      ignored: {},
    }
  },

  // A saved run must never be shown as the result for somebody's own files.
  async uploadDocuments() {
    throw new Error('Your own files need the agent server. Use the example company for now.')
  },

  async startRun() {
    startedAt = Date.now()
    decidedAt = 0
    decisions = {}
    return this.getRun(sample.run_id)
  },

  async getRun(runId) {
    const run: Run = {
      run_id: runId,
      status: 'running',
      activity: doneSoFar(beforeReview, startedAt, REVIEW_AFTER),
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

    const writing = doneSoFar(afterReview, decidedAt, WRITE_FOR)
    run.activity = [...beforeReview, ...writing]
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
        { kind: 'memo', name: 'Credit memo (with every claim)', file_name: 'memo.docx', url: '/sample/memo.docx' },
        { kind: 'slides', name: 'Slides (with every claim)', file_name: 'slides.pptx', url: '/sample/slides.pptx' },
      ],
    }
  },

  // Its own file, because the requests are long and few people open them.
  async getStep(_runId, number) {
    const response = await fetch('/sample/steps.json')
    if (!response.ok) throw new Error('The details could not be loaded.')
    const steps: StepPart[][] = await response.json()
    return steps[number - 1]
  },

  async sendDecisions(runId, reviewed) {
    decisions = reviewed
    decidedAt = Date.now()
    return this.getRun(runId)
  },

  async ask() {
    throw new Error('Questions need the agent server.')
  },

  documentUrl(_caseId, docId) {
    return `/sample/${encodeURIComponent(docId)}`
  },
}
