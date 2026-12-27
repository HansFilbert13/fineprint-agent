import type { Citation } from '@/lib/types'
import { placeWords } from '@/lib/words'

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
      {disagrees && <strong className="against">Disagrees with the borrower</strong>}
      <q>{citation.quote}</q>
      <small>
        From <code>{citation.source_id}</code>
        {citation.locator && `, ${placeWords(citation.locator)}`}
      </small>
    </button>
  )
}
