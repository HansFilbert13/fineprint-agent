import type { Citation, Finding, Handling } from '@/lib/types'
import { CHECKED_WORDS, readable, STATUS_WORDS } from '@/lib/words'
import Explained from './Explained'
import Quote from './Quote'

type Props = {
  finding: Finding
  handling: Handling // who looked at it
  number: number
  total: number
  citation: Citation | null
  onOpen: (citation: Citation) => void
}

/** Closed, it is one line. Open, it shows why and where it came from. */
export default function FindingCard({ finding, handling, number, total, citation, onOpen }: Props) {
  return (
    <details className={`finding ${finding.severity}`}>
      <summary>
        <span className="tags">
          <span className={`tag ${finding.severity}`}>{readable(finding.severity)}</span>
          <span className={`tag ${finding.status}`}>{STATUS_WORDS[finding.status]}</span>
          <span className={`tag by-${handling}`}>{CHECKED_WORDS[handling]}</span>
          <span className="position">
            {number}<span> of {total}</span>
          </span>
        </span>
        <span className="finding-title">{finding.title}</span>
      </summary>

      <Explained text={finding.explanation} />
      <h3>Quotes</h3>
      {finding.citations.map((quoted, index) => (
        <Quote key={index} citation={quoted} isOpen={citation === quoted} onOpen={onOpen} />
      ))}
      <h3>Ask the borrower</h3>
      <p>{finding.follow_up}</p>
    </details>
  )
}
