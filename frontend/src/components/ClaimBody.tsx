import type { Citation, Claim } from '@/lib/types'
import Quote from './Quote'

const VERDICTS = {
  supports: 'The quotes back this claim',
  partly_supports: 'The quotes back only part of this claim',
  does_not_support: 'The quotes do not back this claim',
  conflicts: 'Something disagrees with this claim',
}

type Props = {
  claim: Claim
  citation: Citation | null
  onOpen: (citation: Citation) => void
}

/** The proof for a claim: numbers to look at, its quotes and the second check. */
export default function ClaimBody({ claim, citation, onOpen }: Props) {
  return (
    <>
      {claim.unproven && claim.unproven.length > 0 && (
        <p className="unproven">
          Check {claim.unproven.join(' and ')}: not printed on the pages quoted here. It may come from another page, or the
          agent may have worked it out.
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
        <p>{claim.skeptic_note || 'Code worked this out from the printed figures, so the agent did not question it.'}</p>
      )}
    </>
  )
}
