import { readable } from '@/lib/words'
import Explained from './Explained'

/** What the agent checked without finding a problem. */
export default function Passed({ passed }: { passed: Record<string, string> }) {
  const all = Object.entries(passed)
  if (all.length === 0) return null
  return (
    <details className="passed">
      <summary>Checked, no issue found ({all.length})</summary>
      <dl className="notes">
        {all.map(([name, text]) => (
          <div key={name}>
            <dt>{readable(name)}</dt>
            <dd>
              <Explained text={text} />
            </dd>
          </div>
        ))}
      </dl>
    </details>
  )
}
