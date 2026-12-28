import { useState } from 'react'
import type { Settings } from '@/lib/types'

type Props = {
  settings: Settings | null
  onAddSources: () => void
  onSkip: () => Promise<void>
}

/** There is no audited annual report. The Sources panel adds one, so this only leads there. */
export default function ReportNeeded({ settings, onAddSources, onSkip }: Props) {
  const [isBusy, setIsBusy] = useState(false)

  async function skip() {
    setIsBusy(true)
    await onSkip()
    setIsBusy(false)
  }

  return (
    <div className="welcome">
      <p className="tags">
        <span className="tag high">Red flag</span>
      </p>
      <h2>There is no audited annual report</h2>
      <p>
        Without it, the agent cannot check what the borrower says against audited figures.{' '}
        {settings?.uses_web ? 'Upload it or search for it in Sources.' : 'Upload it in Sources.'}
      </p>
      <div className="actions">
        <button className="main" onClick={onAddSources}>
          Add it in Sources
        </button>
        <button className="quiet" disabled={isBusy} onClick={skip}>
          Go on without it
        </button>
      </div>
      {settings && !settings.uses_web && <p className="hint">Web search is off, because the server has no search key.</p>}
      <p className="hint">If you go on without it, this red flag goes in the report.</p>
    </div>
  )
}
