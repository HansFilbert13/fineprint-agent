import { useRef, useState } from 'react'
import { api, message } from '@/lib/api'
import type { Citation, Claim, Decision, Decisions, Research } from '@/lib/types'
import { readable, STATUS_WORDS } from '@/lib/words'
import Quote from './Quote'

type Props = {
  research: Research
  citation: Citation | null
  onDecide: (decisions: Decisions) => void
  onOpen: (citation: Citation) => void
}

const VERDICTS = {
  supports: 'The quotes back this claim',
  partly_supports: 'The quotes back only part of this claim',
  does_not_support: 'The quotes do not back this claim',
  conflicts: 'Something disagrees with this claim',
}

/** One claim at a time. Nothing is written until a person has checked them all. */
export default function ClaimReview({ research, citation, onDecide, onOpen }: Props) {
  const { claims } = research
  const [decisions, setDecisions] = useState<Decisions>(research.decisions)
  // Go on where the person stopped last time.
  const [index, setIndex] = useState(() => {
    const next = claims.findIndex((claim) => !research.decisions[claim.claim_id])
    return next < 0 ? claims.length : next
  })
  const [problem, setProblem] = useState('')
  const saving = useRef(Promise.resolve())
  const decided = Object.keys(decisions).length
  const claim = claims[index] as Claim | undefined

  function choose(decision: Decision) {
    if (!claim) return
    const latest = { ...decisions, [claim.claim_id]: decision }
    setDecisions(latest)
    setIndex(index + 1)
    // One after the other, so an older answer never replaces a newer one.
    saving.current = saving.current
      .then(() => api.saveDecisions(research.id, latest))
      .then(() => setProblem(''))
      .catch((error) => setProblem(`Your last answer is not saved yet. ${message(error)}`))
  }

  const notice = (problem || research.error) && (
    <p className="unproven" role="alert">
      {problem || `The report was not written: ${research.error}. Your answers are saved, so you can try again.`}
    </p>
  )

  if (!claim) {
    const kept = Object.values(decisions).filter((decision) => decision === 'confirmed').length
    return (
      <>
        {notice}
        <h2>You checked every claim</h2>
        <p>
          {kept} kept and {decided - kept} removed. Removed claims are listed under “Not checked”, so nobody loses track
          of them.
        </p>
        <div className="actions">
          <button className="main" onClick={() => saving.current.then(() => onDecide(decisions))}>
            Write the findings
          </button>
          <button className="quiet" onClick={() => setIndex(claims.length - 1)}>
            Back
          </button>
        </div>
      </>
    )
  }

  const chosen = decisions[claim.claim_id]
  return (
    <>
      {notice}
      <div className="review-top">
        <h2>
          Claim {index + 1} of {claims.length}
        </h2>
        <progress value={decided} max={claims.length} aria-label="Claims checked" />
      </div>
      <p className="hint">Is this correct, and do the quotes prove it?</p>

      <div className="actions">
        <button className="main" aria-pressed={chosen === 'confirmed'} onClick={() => choose('confirmed')}>
          Keep
        </button>
        <button className="remove" aria-pressed={chosen === 'rejected'} onClick={() => choose('rejected')}>
          Remove
        </button>
        <button className="quiet" disabled={index === 0} onClick={() => setIndex(index - 1)}>
          Back
        </button>
        {chosen && <span className="hint">You chose to {chosen === 'confirmed' ? 'keep' : 'remove'} it.</span>}
      </div>

      <article className="claim">
        <p className="tags">
          <span className={`tag ${claim.status}`}>{STATUS_WORDS[claim.status]}</span>
          {claim.rule_id && <span className="tag">Rule: {readable(claim.rule_id)}</span>}
        </p>
        <p className="claim-text">{claim.text}</p>
        {claim.unproven && claim.unproven.length > 0 && (
          <p className="unproven">
            Check {claim.unproven.join(' and ')}: not printed on the pages quoted here. It may come from another page, or
            the agent may have worked it out.
          </p>
        )}

        <h3>Quotes</h3>
        {claim.evidence.map((evidence, number) => (
          <Quote
            key={number}
            citation={evidence.citation}
            disagrees={!evidence.supports}
            isOpen={citation === evidence.citation}
            onOpen={onOpen}
          />
        ))}

        <h3>Second check</h3>
        {claim.skeptic_verdict ? (
          <p>
            <strong>{VERDICTS[claim.skeptic_verdict]}.</strong> {claim.skeptic_note}
          </p>
        ) : (
          <p>
            {claim.skeptic_note || 'Code worked this out from the printed figures, so the agent did not question it.'}
          </p>
        )}
      </article>
    </>
  )
}
