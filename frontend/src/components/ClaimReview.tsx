import { useRef, useState } from 'react'
import { api, message } from '@/lib/api'
import type { Citation, Decision, Decisions, Research } from '@/lib/types'
import { count, handlingOf, readable, STATUS_WORDS } from '@/lib/words'
import ClaimBody from './ClaimBody'
import Explained from './Explained'
import FullAnalysis from './FullAnalysis'

type Props = {
  research: Research
  citation: Citation | null
  onDecide: (decisions: Decisions) => Promise<void>
  onOpen: (citation: Citation) => void
}

/** First the questions, one at a time: only serious claims that may be wrong. Then the whole analysis, before anything is written. */
export default function ClaimReview({ research, citation, onDecide, onOpen }: Props) {
  const { claims } = research
  const questions = claims.filter((claim) => handlingOf(claim) === 'ask')
  const [decisions, setDecisions] = useState<Decisions>(research.decisions)
  // Go on where the person stopped last time.
  const [index, setIndex] = useState(() => {
    const next = questions.findIndex((claim) => !research.decisions[claim.claim_id])
    return next < 0 ? questions.length : next
  })
  const [problem, setProblem] = useState('')
  const saving = useRef(Promise.resolve())
  const claim = questions.at(index)
  const answered = questions.filter(({ claim_id }) => decisions[claim_id]).length

  /** null takes an answer back, so a claim that needed none is kept again. */
  function decide(id: string, decision: Decision | null) {
    const { [id]: _, ...others } = decisions
    const latest = decision ? { ...others, [id]: decision } : others
    setDecisions(latest)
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
    return (
      <>
        {notice}
        <FullAnalysis
          research={research}
          decisions={decisions}
          citation={citation}
          onOpen={onOpen}
          onDecide={decide}
          onBack={questions.length > 0 ? () => setIndex(questions.length - 1) : null}
          onWrite={() => saving.current.then(() => onDecide(decisions))}
        />
      </>
    )
  }

  const chosen = decisions[claim.claim_id]
  const others = claims.length - questions.length

  function answer(decision: Decision) {
    if (!claim) return
    decide(claim.claim_id, decision)
    setIndex(index + 1)
  }

  return (
    <div className="review">
      {notice}
      <div className="review-top">
        <h2>
          Claim {index + 1} of {questions.length}
        </h2>
        <progress value={answered} max={questions.length} aria-label="Claims checked" />
      </div>
      <p className="hint">
        These are serious, and the agent is not sure about them.
        {others > 0 && ` It kept ${count(others, 'other claim')} without asking. You see them all before the report is written.`}
      </p>

      <article className={`claim ${claim.severity ?? ''}`} key={claim.claim_id}>
        <p className="tags">
          {claim.severity && <span className={`tag ${claim.severity}`}>{readable(claim.severity)}</span>}
          <span className={`tag ${claim.status}`}>{STATUS_WORDS[claim.status]}</span>
        </p>
        <Explained text={claim.text} isLarge />

        <p className="ask-line">Is this correct, and do the quotes prove it?</p>
        <div className="actions">
          <button className="main" aria-pressed={chosen === 'confirmed'} onClick={() => answer('confirmed')}>
            Keep
          </button>
          <button className="remove" aria-pressed={chosen === 'rejected'} onClick={() => answer('rejected')}>
            Remove
          </button>
          <button className="quiet" disabled={index === 0} onClick={() => setIndex(index - 1)}>
            Back
          </button>
          {chosen && <span className="hint">You chose to {chosen === 'confirmed' ? 'keep' : 'remove'} it.</span>}
        </div>

        <ClaimBody claim={claim} citation={citation} onOpen={onOpen} />
      </article>
    </div>
  )
}
