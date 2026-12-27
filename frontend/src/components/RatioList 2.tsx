import { useId } from 'react'
import type { Ratio, Research } from '@/lib/types'

/** Every ratio, with a colour only where a source or last year gives a reason for one. */
export default function RatioList({ research }: { research: Research }) {
  const id = useId() // the list can be on the screen twice
  const ratios = research.ratios?.length ? research.ratios : fromOlderReview(research.measures)
  if (ratios.length === 0) return null
  return (
    <section aria-labelledby={id}>
      <h3 id={id}>Ratios</h3>
      <p className="hint">No colour means no clear sign either way. Most limits are guides, not Hong Kong lending rules.</p>
      <dl className="ratios">
        {ratios.map((ratio) => (
          <div key={ratio.name} className={ratio.colour ?? ''}>
            <dt>{ratio.name}</dt>
            <dd className="ratio-value">
              {ratio.value}
              {ratio.before && <small>last year {ratio.before}</small>}
            </dd>
            <dd className="ratio-about">
              {ratio.verdict && <span className="verdict">{ratio.verdict}</span>}
              {ratio.meaning}
              {ratio.based_on && <small>Based on: {ratio.based_on}</small>}
            </dd>
          </div>
        ))}
      </dl>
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
