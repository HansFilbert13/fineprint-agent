import { useState } from 'react'
import { calculated, headline } from '@/lib/explain'
import { smoothly } from '@/lib/motion'
import type { Citation, Claim, Decision, Decisions, Handling, Research } from '@/lib/types'
import { CHECKED_WORDS, count, handlingOf, readable, STATUS_WORDS } from '@/lib/words'
import ClaimBody from './ClaimBody'
import Explained from './Explained'
import Notes from './Notes'
import Passed from './Passed'
import RatioList from './RatioList'
import SeverityColumns from './SeverityColumns'

type Props = {
  research: Research
  decisions: Decisions
  citation: Citation | null
  onOpen: (citation: Citation) => void
  onDecide: (id: string, decision: Decision | null) => void
  onBack: (() => void) | null // null if there were no questions
  onWrite: () => Promise<void>
}

const GROUPS: { handling: Handling; about: string }[] = [
  { handling: 'ask', about: 'You kept these.' },
  {
    handling: 'unsure',
    about: 'A check raised a doubt. They are not of high severity, so they were kept and will carry this label.',
  },
  { handling: 'kept', about: 'Their quotes or figures are in the documents, and no check raised a doubt.' },
]

/** Everything the agent found, before the report is written. Nothing is in the report that was not here. */
export default function FullAnalysis({ research, decisions, citation, onOpen, onDecide, onBack, onWrite }: Props) {
  const [isWriting, setIsWriting] = useState(false)
  const { claims } = research
  const removed = claims.filter((claim) => decisions[claim.claim_id] === 'rejected')
  const kept = claims.filter((claim) => decisions[claim.claim_id] !== 'rejected')
  const automatic = kept.filter((claim) => handlingOf(claim) !== 'ask')
  const high = automatic.filter((claim) => claim.severity === 'high').length
  const unsure = automatic.filter((claim) => handlingOf(claim) === 'unsure').length

  async function write() {
    setIsWriting(true) // a second click would write it twice
    await onWrite()
    setIsWriting(false)
  }

  /** What to do with a claim: remove it, or put it back the way it was. */
  function change(claim: Claim) {
    if (decisions[claim.claim_id] !== 'rejected') return onDecide(claim.claim_id, 'rejected')
    onDecide(claim.claim_id, handlingOf(claim) === 'ask' ? 'confirmed' : null)
  }

  const show = (claim: Claim) => ({
    id: claim.claim_id,
    // The report gives a claim about no known check a medium severity too.
    severity: claim.severity ?? ('medium' as const),
    card: (
      <AnalysisCard
        claim={claim}
        isRemoved={decisions[claim.claim_id] === 'rejected'}
        citation={citation}
        onOpen={onOpen}
        onChange={() => smoothly(() => change(claim))}
      />
    ),
  })

  return (
    <div className="review analysis">
      <h2>The full analysis</h2>
      <p className="hint">Nothing is written yet. Open a claim to see why it is here, and remove what is wrong.</p>
      {automatic.length > 0 && (
        <p className="told">
          <strong>{count(automatic.length, 'claim')}</strong> {automatic.length === 1 ? 'was' : 'were'} kept without asking
          you: <strong>{high}</strong> of high severity, and <strong>{unsure}</strong> not fully confirmed.
        </p>
      )}

      {GROUPS.map(({ handling, about }) => {
        const group = kept.filter((claim) => handlingOf(claim) === handling)
        return (
          group.length > 0 && (
            <section key={handling} aria-label={CHECKED_WORDS[handling]}>
              <h3 className="group-name">
                {CHECKED_WORDS[handling]} <span>{group.length}</span>
              </h3>
              <p className="hint">{about}</p>
              <SeverityColumns items={group.map(show)} />
            </section>
          )
        )
      })}

      {removed.length > 0 && (
        <section aria-label="Removed by you">
          <h3 className="group-name">
            Removed by you <span>{removed.length}</span>
          </h3>
          <p className="hint">Not in the findings. The report lists them as removed, so nobody loses track of them.</p>
          <SeverityColumns items={removed.map(show)} />
        </section>
      )}

      {research.ratios && research.ratios.length > 0 && (
        <details className="passed">
          <summary>All ratios ({research.ratios.length})</summary>
          <RatioList research={research} />
        </details>
      )}
      <Passed passed={research.passed} />
      <Notes notes={{ ...research.ignored, ...research.not_checked }} />

      <div className="write">
        <button className="main" disabled={isWriting} onClick={write}>
          Write the report
        </button>
        {onBack && (
          <button className="quiet" onClick={onBack}>
            Back to the questions
          </button>
        )}
        <span className="hint">
          {kept.length} kept, {removed.length} removed
        </span>
      </div>
    </div>
  )
}

type CardProps = {
  claim: Claim
  isRemoved: boolean
  citation: Citation | null
  onOpen: (citation: Citation) => void
  onChange: () => void
}

/** Closed, it is one line with a button. Open, it shows everything about the claim. */
function AnalysisCard({ claim, isRemoved, citation, onOpen, onChange }: CardProps) {
  return (
    <div className={`finding-row ${isRemoved ? 'gone' : ''}`}>
      <details className={`finding ${claim.severity ?? ''}`}>
        <summary>
          <span className="tags">
            {claim.severity && <span className={`tag ${claim.severity}`}>{readable(claim.severity)}</span>}
            <span className={`tag ${claim.status}`}>{STATUS_WORDS[claim.status]}</span>
          </span>
          <span className="finding-title">{headline(claim.text)}</span>
        </summary>
        {calculated(claim.text) && <Explained text={claim.text} />}
        <h3>Why it was {handlingOf(claim) === 'ask' ? 'a question for you' : 'kept without asking'}</h3>
        <p>{why(claim)}</p>
        <ClaimBody claim={claim} citation={citation} onOpen={onOpen} />
      </details>
      <button className={isRemoved ? 'quiet' : 'remove'} onClick={onChange}>
        {isRemoved ? 'Put back' : 'Remove'}
      </button>
    </div>
  )
}

function why(claim: Claim): string {
  switch (handlingOf(claim)) {
    case 'ask':
      return claim.severity ? 'It is serious, and a check raised a doubt.' : 'A check raised a doubt, and it is about none of the known checks.'
    case 'unsure':
      return `A check raised a doubt, but it is of ${claim.severity} severity.`
    case 'kept':
      return claim.skeptic_verdict
        ? 'Code found the quotes in the documents, and the second check agrees that they back this claim.'
        : 'Code worked it out from figures that it found in the documents.'
  }
}

