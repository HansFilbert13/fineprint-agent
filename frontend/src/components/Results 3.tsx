import { useState } from 'react'
import type { Citation, Research, Severity } from '@/lib/types'
import { count, handlingOf, readable } from '@/lib/words'
import FindingCard from './FindingCard'
import Passed from './Passed'
import QuestionBox from './QuestionBox'

const LEVELS: Severity[] = ['high', 'medium', 'low']

type Props = {
  research: Research
  citation: Citation | null
  onOpen: (citation: Citation) => void
}

export default function Results({ research, citation, onOpen }: Props) {
  const [level, setLevel] = useState<Severity | 'all'>('all')
  const shown = research.findings.filter((finding) => level === 'all' || finding.severity === level)
  const byFinding = new Map(research.claims.map((claim) => [`f-${claim.claim_id}`, claim]))

  return (
    <div className="results">
      <div className="results-list">
        <h2>{count(research.findings.length, 'finding')}</h2>
        <div className="filter" role="group" aria-label="Show findings by severity">
          <button aria-pressed={level === 'all'} onClick={() => setLevel('all')}>
            All
          </button>
          {LEVELS.map((name) => {
            const total = research.findings.filter((finding) => finding.severity === name).length
            return (
              <button key={name} aria-pressed={level === name} disabled={total === 0} onClick={() => setLevel(name)}>
                {readable(name)} {total}
              </button>
            )
          })}
        </div>

        {research.names_hidden !== null && (
          <p className="hint">
            {research.names_hidden
              ? 'Names were hidden from the model in this review.'
              : 'Names were not hidden from the model in this review.'}
          </p>
        )}
        {research.findings.length === 0 && (
          <p>Nothing is in the report. That does not mean the borrower is fine: check what was removed on the left.</p>
        )}
        {shown.map((finding, index) => (
          <FindingCard
            key={finding.finding_id}
            finding={finding}
            handling={handlingOf(byFinding.get(finding.finding_id))}
            number={index + 1}
            total={shown.length}
            citation={citation}
            onOpen={onOpen}
          />
        ))}

        <Passed passed={research.passed} />
      </div>
      <QuestionBox researchId={research.id} citation={citation} onOpen={onOpen} />
    </div>
  )
}
