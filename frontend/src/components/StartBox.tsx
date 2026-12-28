import { useState } from 'react'
import type { Research, Settings } from '@/lib/types'
import PrivacyBox from './PrivacyBox'

type Props = {
  research: Research
  settings: Settings | null // null while the server does not answer
  onStart: (maySendNames: boolean) => Promise<void>
  children: string // the words on the button
}

/** The button that starts a review, and above it who will see the names in the files. */
export default function StartBox({ research, settings, onStart, children }: Props) {
  const [isHiding, setIsHiding] = useState(research.hide_names)
  const [isAllowed, setIsAllowed] = useState(false) // to send the names
  const [isChoosing, setIsChoosing] = useState(false) // the privacy choice is not saved yet
  const [isStarting, setIsStarting] = useState(false)
  const hasFiles = research.documents.length > 0
  const showsNames = Boolean(settings?.sends_to && hasFiles && !(settings.hides_names && isHiding))
  const mustAllow = showsNames && !research.is_example
  const isReady = settings !== null && hasFiles && (!mustAllow || isAllowed)

  async function start() {
    setIsStarting(true) // a second click would start, and pay for, a second review
    await onStart(mustAllow && isAllowed)
    setIsStarting(false)
  }

  const warning = showsNames && (
    <div className="confirm">
      <p role="alert">{settings?.sends_to} will see every name, address and ID number in these files.</p>
      {mustAllow && (
        <label>
          <input type="checkbox" checked={isAllowed} onChange={(event) => setIsAllowed(event.target.checked)} />
          <span>I understand, and I am allowed to send them.</span>
        </label>
      )}
    </div>
  )

  return (
    <>
      {settings?.hides_names && hasFiles ? (
        <PrivacyBox
          key={research.documents.map((doc) => doc.name).join()}
          researchId={research.id}
          warning={warning}
          onBusy={setIsChoosing}
          onChoice={(hideNames) => {
            setIsHiding(hideNames)
            setIsAllowed(false) // a new choice needs a new yes
          }}
        />
      ) : (
        warning
      )}
      <button className="main" disabled={!isReady || isStarting || isChoosing} onClick={start}>
        {children}
      </button>
    </>
  )
}
