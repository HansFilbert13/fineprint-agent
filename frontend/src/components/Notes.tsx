import { headline } from '@/lib/explain'
import { readable } from '@/lib/words'
import { Marked } from './Explained'

const REMOVED = 'removed by the reviewer: ' // written by the agent before a removed claim
const NEEDS_ACTION = /could not be read|could not be opened|\bplease\b|send a|nobody looked|did not answer|the model failed/i

/** What was not checked. The notes that ask for something come first, and removed claims are together at the end. */
export default function Notes({ notes }: { notes: Record<string, string> }) {
  // The ratios on the right show these, with their result.
  const all = Object.entries(notes).filter(([, reason]) => !reason.startsWith('already covered by'))
  const removed = all.filter(([, reason]) => reason.startsWith(REMOVED))
  const open = all.filter(([, reason]) => !reason.startsWith(REMOVED))
  const urgent = open.filter(([, reason]) => NEEDS_ACTION.test(reason))
  const others = open.filter(([, reason]) => !NEEDS_ACTION.test(reason))
  return (
    <>
      {open.length > 0 && (
        <>
          <h3>Not checked</h3>
          <dl className="notes">
            {[...urgent, ...others].map(([name, reason]) => (
              <div key={name} className={NEEDS_ACTION.test(reason) ? 'urgent' : ''}>
                <dt>{readable(name)}</dt>
                <dd>{readable(reason)}</dd>
              </div>
            ))}
          </dl>
        </>
      )}
      {removed.length > 0 && (
        <>
          <h3>Removed by the reviewer ({removed.length})</h3>
          <ul className="removed">
            {removed.map(([name, reason]) => (
              <li key={name}>
                <Marked text={headline(reason.slice(REMOVED.length))} />
              </li>
            ))}
          </ul>
        </>
      )}
    </>
  )
}
