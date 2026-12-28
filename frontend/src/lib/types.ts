// The same shapes as backend/src/fineprint/contract.py, agent/state.py, api/store.py and api/server.py.
// Do not rename a field here without changing it there too.

export type Severity = 'high' | 'medium' | 'low'
export type Status = 'verified' | 'single_source' | 'contradicted' | 'unverifiable'
export type FindingType = 'contradiction' | 'missing' | 'red_flag' | 'question'
export type ResearchStatus = 'not_started' | 'running' | 'waiting_for_accounts' | 'waiting_for_review' | 'writing' | 'done' | 'failed' | 'stopped'
export type Agent = 'credit'
export type OutputKind = 'memo' | 'slides'

export type Decision = 'confirmed' | 'rejected'
export type Handling = 'ask' | 'unsure' | 'kept' // who must look at a claim, see agent/review.py
export type Decisions = Record<string, Decision> // by claim_id

export type Citation = {
  source_id: string
  kind: 'upload' | 'web'
  locator: string
  quote: string
  tier: number | null
  retrieved_at: string
  snapshot_path: string | null
}

export type Finding = {
  finding_id: string
  type: FindingType
  title: string
  explanation: string
  severity: Severity
  status: Status
  citations: Citation[]
  documents_searched: string[]
  follow_up: string
  check_id: string | null
}

export type Evidence = {
  citation: Citation
  origin: string
  supports: boolean
}

export type Claim = {
  claim_id: string
  rule_id: string | null
  check_id: string | null
  text: string
  evidence: Evidence[]
  status: Status
  skeptic_verdict: 'supports' | 'partly_supports' | 'does_not_support' | 'conflicts' | null
  skeptic_note: string
  unproven?: string[] // numbers in text that no quoted page prints. Older saved runs do not have it
  severity?: Severity | null
  handling?: Handling | null // older saved runs do not have it, and a person saw every claim
  human_decision: Decision | null
}

/** One ratio for the right panel. */
export type Ratio = {
  name: string
  value: string
  before: string // last year, or empty
  meaning: string
  colour: 'green' | 'red' | null // null: no clear sign either way
  verdict: string // the colour in words
  based_on: string
}

export type DocumentInfo = {
  doc_id: string
  name: string
  pages: number
  kind: 'pdf' | 'docx' | 'xlsx' | 'txt'
}

export type Settings = {
  model: string
  sends_to: string | null // who gets the text of the files, null if it stays on this computer
  practice: boolean // prepared answers, no model
  uses_web: boolean // a web search sends the name of the borrower to the search service
}

export type OutputFile = {
  kind: 'memo' | 'slides' | 'report'
  name: string // for people
  is_edited: boolean // the user changed it by hand
  file_name: string
  url: string
}

/** One line of the log. */
export type Step = {
  text: string
  kind: 'model' | 'tool' | 'code'
  failed: boolean
  seconds: number | null
  tokens: { input: number; output: number } | null
}

/** The technical side of a step: what was sent, or what came back. */
export type StepPart = {
  title: string
  text: string
}

/** One card on the home page. */
export type Summary = {
  id: string
  name: string
  agent: Agent
  status: ResearchStatus
  created_at: string
  updated_at: string
  file_count: number
  finding_count: number
}

export type NewResearch = {
  name: string
  agent: Agent
  outputs: OutputKind[]
  design: string // how the files look, see designs.ts
}

/** What code did not find in the files. "evidence": there is only an application. */
export type MissingFile = 'application' | 'evidence' | 'report'

/** One borrower's files, and everything the agent found in them. */
export type Research = {
  id: string
  name: string
  agent: Agent
  status: ResearchStatus
  created_at: string
  updated_at: string
  outputs: OutputKind[] // the files the user wants
  design: string // how they look, see designs.ts
  is_example: boolean
  chat_allowed: boolean // the online model may see the chat. False for a review from before the chat was saved
  documents: DocumentInfo[]
  titles: Record<string, string> // a clean name for a file, by doc_id, if code found one
  ignored: Record<string, string> // files that will not be read, and why
  activity: Step[] // what the agent has done so far, newest last
  claims: Claim[] // to review, once status is waiting_for_review
  decisions: Decisions // the answers so far
  findings: Finding[]
  passed: Record<string, string>
  not_checked: Record<string, string>
  measures: Record<string, string>
  ratios?: Ratio[] // empty for a review from before there was a panel
  files: OutputFile[]
  error: string | null
  missing?: MissingFile[] // while status is waiting_for_accounts. Not there for older researches
  borrower: string // the name that code found, for the search below
  reports: FoundReport[] | null // what the last web search found. null: not searched
  web_files: Record<string, string> // files that came from the web, and their address
  new_files: string[] // added after the review, so it does not know them yet
  rerun_error: string | null // why checking again failed. The older result is still here
}

/** An annual report that a web search found. The user decides if it is the right one. */
export type FoundReport = {
  url: string
  title: string
  site: string
  is_file: boolean // a PDF that can be added. If not, it is a page to open
}

/** A change that the agent suggests. Nothing happens until the user approves it. See agent/actions.py. */
export type Card = {
  action: string
  arguments: Record<string, unknown>
  title: string
  effect: string
  uses_credit: boolean
  status: 'waiting' | 'working' | 'approved' | 'cancelled' | 'failed'
  asks_names: boolean // the user must also confirm that the names in the files may be sent
  problem: string
}

export type Message = {
  number: number // the first one is 1
  role: 'user' | 'agent'
  text: string
  citations: Citation[]
  based_on: string[] // the parts of the review that the answer rests on
  card: Card | null
  is_problem: boolean // it could not be answered, and text says why
  at: string
}

/** The whole chat, and the research as it is now, because an approved card can change it. */
export type Chat = {
  messages: Message[]
  research: Research
}
