import { useState } from 'react'
import PrivacyBox from './PrivacyBox'
import type { Research, Settings } from '@/lib/types'

type Props = {
  research: Research
  settings: Settings | null // null while the server does not answer
  onStart: (isMadeUp: boolean) => Promise<void>
}

/** Before the review: what it does, and who will see the files. Also after a problem, to try again. */
export default function Welcome({ research, settings, onStart }: Props) {
  const [isMadeUp, setIsMadeUp] = useState(false)
  const [isChoosing, setIsChoosing] = useState(false) // the privacy choice is not saved yet
  const [isStarting, setIsStarting] = useState(false)
  const hasFiles = research.documents.length > 0
  const hasStopped = research.status !== 'not_started'
  const mustConfirm = Boolean(settings?.sends_to && hasFiles && !research.is_example)
  const isReady = settings !== null && hasFiles && (!mustConfirm || isMadeUp)

  async function start() {
    setIsStarting(true) // a second click would start, and pay for, a second review
    await onStart(isMadeUp)
    setIsStarting(false)
  }

  return (
    <div className="welcome">
      {hasStopped ? (
        <>
          <h2>The review stopped</h2>
          <p>{research.error ?? 'The agent did not say why.'}</p>
        </>
      ) : (
        <>
          <h2>Check what a borrower says against what the documents show</h2>
          <p>
            The agent reads every file, questions its own claims and shows a quote for each one. You decide what goes in
            the report. It does not decide whether to lend.
          </p>
        </>
      )}

      {mustConfirm && (
        <label className="confirm">
          <input type="checkbox" checked={isMadeUp} onChange={(event) => setIsMadeUp(event.target.checked)} />
          <span>These files are about a made-up company. Files of a real borrower must not be sent to an online model.</span>
        </label>
      )}

      {settings?.hides_names && hasFiles && (
        <PrivacyBox
          key={research.documents.map((doc) => doc.name).join()}
          researchId={research.id}
          sendsTo={settings.sends_to ?? 'The model'}
          onBusy={setIsChoosing}
        />
      )}

      <button className="main" disabled={!isReady || isStarting || isChoosing} onClick={start}>
        {hasStopped ? 'Start again' : 'Check this application'}
      </button>
      {!hasFiles && <p className="hint">Add files on the left first, or use the example company.</p>}
      {hasFiles && settings?.sends_to && (
        <p className="hint">
          This sends the text of the files to {settings.sends_to} and uses your API credit.
          {settings.uses_web && ' A web search also sends the name of the borrower to the search service.'}
        </p>
      )}
    </div>
  )
}
