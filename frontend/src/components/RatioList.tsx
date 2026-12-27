import { useId, useState } from 'react'
import type { Ratio, Research } from '@/lib/types'

/** Every ratio as a small tile. Press one to read what it means and what its colour rests on. */
export default function RatioList({ research }: { research: Research }) {
  const id = useId() // the list can be on the screen twice
  const [open, setOpen] = useState('')
  const ratios = research.ratios?.length ? research.ratios : fromOlderReview(research.measures)
  if (ratios.length === 0) return null
  return (
    <section aria-labelledby={id}>
      <h3 id={id}>Ratios</h3>
      <p className="hint">Press one to see what it means. No colour means no clear sign.</p>
      <ul className="ratios">
        {ratios.map((ratio) => {
          const isOpen = open === ratio.name
          return (
            <li key={ratio.name} className={`${ratio.colour ?? ''} ${isOpen ? 'open' : ''}`}>
              <button aria-expanded={isOpen} onClick={() => setOpen(isOpen ? '' : ratio.name)}>
                <span className="ratio-name">{ratio.name}</span>
                <span className="ratio-value">{ratio.value}</span>
                {/* In words too, for people who cannot see the colour. */}
                {ratio.verdict && <span className="verdict">{ratio.verdict}</span>}
              </button>
              {isOpen && (
                <div className="ratio-about">
                  <p>{ratio.meaning}</p>
                  {ratio.before && <small>Last year: {ratio.before}</small>}
                  {ratio.based_on && <small>Based on: {ratio.based_on}</small>}
                </div>
              )}
            </li>
          )
        })}
      </ul>
      <p className="hint small">Most limits are guides, not Hong Kong lending rules.</p>
    </section>
  )
}

/** A review from before there was a panel only has "Name (how)": "value, last year value". */
function fromOlderReview(measures: Record<string, string>): Ratio[] {
  return Object.entries(measures).map(([name, text]) => {
    const [title, how] = name.split(' (')
    const [value, before = ''] = text.split(', last year ')
    return { name: title, value, before, meaning: how?.replace(/\)$/, '') ?? '', colour: null, verdict: '', based_on: '' }
  })
}
