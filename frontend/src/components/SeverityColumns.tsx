import type { ReactNode } from 'react'
import type { Severity } from '@/lib/types'
import { readable } from '@/lib/words'

export const LEVELS: Severity[] = ['high', 'medium', 'low']

export type Item = {
  id: string
  severity: Severity
  card: ReactNode // a card that can open, see .finding in globals.css
}

/** High, medium and low next to each other. The column with an open card gets wider. On a narrow panel they are stacked. */
export default function SeverityColumns({ items }: { items: Item[] }) {
  const columns = LEVELS.map((level) => ({ level, cards: items.filter((item) => item.severity === level) })).filter(
    ({ cards }) => cards.length > 0,
  )
  return (
    <div className="columns-room">
      <div className={`columns ${['', 'one', 'two'][columns.length] ?? ''}`}>
        {columns.map(({ level, cards }) => (
          <section key={level} className={`column ${level}`} aria-label={`${readable(level)} severity`}>
            <h3>
              {readable(level)} <span>{cards.length}</span>
            </h3>
            {cards.map(({ id, card }) => (
              <div key={id}>{card}</div>
            ))}
          </section>
        ))}
      </div>
    </div>
  )
}
