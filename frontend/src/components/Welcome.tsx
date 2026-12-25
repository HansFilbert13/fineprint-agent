import { useState } from 'react'
import type { Case, Settings } from '@/lib/types'

type Props = {
  borrower: Case | null
  settings: Settings | null // null while the server does not answer
  onStart: (isMadeUp: boolean) => Promise<void>
}

/** Before the review: what it does, and who will see the files. */
export default function Welcome({ borrower, settings, onStart }: Props) {
  const [isMadeUp, setIsMadeUp] = useState(false)
  const [isStarting, setIsStarting] = useState(false)
  const mustConfirm = Boolean(settings?.sends_to && borrower && !borrower.is_example)
  const isReady = settings !== null && Boolean(borrower?.documents.length) && (!mustConfirm || isMadeUp)

  async function start() {
    setIsStarting(true) // a second click would start, and pay for, a second review
    await onStart(isMadeUp)
    setIsStarting(false)
  }

  return (
    <div className="welcome">
      <h2>Check what a borrower says against what the documents show</h2>
      <p>
        The agent reads every file, questions its own claims and shows a quote for each one. You decide what goes in the
        report. It does not decide whether to lend.
      </p>

      {mustConfirm && (
        <label className="confirm">
          <input type="checkbox" checked={isMadeUp} onChange={(event) => setIsMadeUp(event.target.checked)} />
          <span>These files are about a made-up company. Files of a real borrower must not be sent to an online model.</span>
        </label>
      )}

      <button className="main" disabled={!isReady || isStarting} onClick={start}>
        Check this application
      </button>
      {!borrower && <p className="hint">Add files on the left first, or use the example company.</p>}
      {borrower && settings?.sends_to && (
        <p className="hint">This sends the text of the files to {settings.sends_to} and uses your API credit.</p>
      )}
    </div>
  )
}
