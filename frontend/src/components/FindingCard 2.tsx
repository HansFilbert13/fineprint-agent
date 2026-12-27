import type { Citation, Finding } from '@/lib/types'
import { readable, STATUS_WORDS } from '@/lib/words'
import Quote from './Quote'

type Props = {
  finding: Finding
  citation: Citation | null
  onOpen: (citation: Citation) => void
}

/** Closed, it is one line. Open, it shows why and where it came from. */
export default function FindingCard({ finding, citation, onOpen }: Props) {
  return (
    <details className="finding">
      <summary>
        <span className="tags">
          <span className={`tag ${finding.severity}`}>{readable(finding.severity)}</span>
          <span className={`tag ${finding.status}`}>{STATUS_WORDS[finding.status]}</span>
        </span>
        <span className="finding-title">{finding.title}</span>
      </summary>

      <p>{finding.explanation}</p>
      <h3>Quotes</h3>
      {finding.citations.map((quoted, index) => (
        <Quote key={index} citation={quoted} isOpen={citation === quoted} onOpen={onOpen} />
      ))}
      <h3>Ask the borrower</h3>
      <p>{finding.follow_up}</p>
    </details>
  )
}
