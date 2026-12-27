import type { Citation } from '@/lib/types'

type Props = {
  citation: Citation
  isOpen: boolean
  disagrees?: boolean // with what the borrower says
  onOpen: (citation: Citation) => void
}

/** One quote. Click it to see the page it came from. */
export default function Quote({ citation, isOpen, disagrees, onOpen }: Props) {
  return (
    <button className="quote" aria-pressed={isOpen} onClick={() => onOpen(citation)}>
      <q>{citation.quote}</q>
      <small>
        {disagrees && <strong className="against">Disagrees with the borrower. </strong>}
        {citation.source_id}, {citation.locator}
      </small>
    </button>
  )
}
