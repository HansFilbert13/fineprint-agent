import { useState } from 'react'
import type { Citation, Research, Severity } from '@/lib/types'
import { count, readable } from '@/lib/words'
import FindingCard from './FindingCard'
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
  const passed = Object.entries(research.passed)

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
        {shown.map((finding) => (
          <FindingCard key={finding.finding_id} finding={finding} citation={citation} onOpen={onOpen} />
        ))}

        {passed.length > 0 && (
          <details className="passed">
            <summary>Checked, no issue found ({passed.length})</summary>
            <dl className="notes">
              {passed.map(([name, text]) => (
                <div key={name}>
                  <dt>{readable(name)}</dt>
                  <dd>{text}</dd>
                </div>
              ))}
            </dl>
          </details>
        )}
      </div>
      <QuestionBox researchId={research.id} citation={citation} onOpen={onOpen} />
    </div>
  )
}
