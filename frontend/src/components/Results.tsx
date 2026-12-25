import { useState } from 'react'
import type { Citation, Run, Severity } from '@/lib/types'
import { count, readable } from '@/lib/words'
import FindingCard from './FindingCard'
import QuestionBox from './QuestionBox'

const LEVELS: Severity[] = ['high', 'medium', 'low']

type Props = {
  run: Run
  citation: Citation | null
  onOpen: (citation: Citation) => void
}

export default function Results({ run, citation, onOpen }: Props) {
  const [level, setLevel] = useState<Severity | 'all'>('all')
  const shown = run.findings.filter((finding) => level === 'all' || finding.severity === level)
  const passed = Object.entries(run.passed)

  return (
    <div className="results">
      <div className="results-list">
        <h2>{count(run.findings.length, 'finding')}</h2>
        <div className="filter" role="group" aria-label="Show findings by severity">
          <button aria-pressed={level === 'all'} onClick={() => setLevel('all')}>
            All
          </button>
          {LEVELS.map((name) => {
            const total = run.findings.filter((finding) => finding.severity === name).length
            return (
              <button key={name} aria-pressed={level === name} disabled={total === 0} onClick={() => setLevel(name)}>
                {readable(name)} {total}
              </button>
            )
          })}
        </div>

        {run.findings.length === 0 && (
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
      <QuestionBox runId={run.run_id} citation={citation} onOpen={onOpen} />
    </div>
  )
}
