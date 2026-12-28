import { useState } from 'react'
import type { MissingFile, Settings } from '@/lib/types'

type Props = {
  missing?: MissingFile[]
  settings: Settings | null
  onAddSources: () => void
  onSkip: () => Promise<void>
}

/** What each message says. "both" is for files that are neither an application nor an audited report. */
const MESSAGES = {
  application: {
    title: 'No loan application found',
    why: 'Without it, the agent does not know what the borrower says, so there is nothing to check.',
  },
  evidence: {
    title: 'No evidence found',
    why: 'There is only a loan application. The agent needs other files to check it against, above all the audited annual report.',
  },
  report: {
    title: 'No audited annual report found',
    why: 'Without it, the agent cannot check what the borrower says against audited figures.',
  },
  both: {
    title: 'No loan application and no audited annual report found',
    why: 'The agent compares what the borrower says in the application with the audited figures, so it needs both.',
  },
}

/** A file is missing. The Sources panel adds it, so this only says which one and leads there. */
export default function ReportNeeded({ missing = [], settings, onAddSources, onSkip }: Props) {
  const [isBusy, setIsBusy] = useState(false)
  const needsReport = missing.length === 0 || missing.some((file) => file !== 'application')
  const { title, why } = MESSAGES[missing.length > 1 ? 'both' : (missing[0] ?? 'report')]

  async function skip() {
    setIsBusy(true)
    await onSkip()
    setIsBusy(false)
  }

  return (
    <div className="welcome">
      <p className="tags">
        {needsReport ? <span className="tag high">Red flag</span> : <span className="tag medium">Missing file</span>}
      </p>
      <h2>{title}</h2>
      <p>
        {why}{' '}
        {needsReport && settings?.uses_web
          ? 'Upload what is missing in Sources. You can also search for the annual report there.'
          : 'Upload what is missing in Sources.'}
      </p>
      <div className="actions">
        <button className="main" onClick={onAddSources}>
          Add it in Sources
        </button>
        <button className="quiet" disabled={isBusy} onClick={skip}>
          Go on without it
        </button>
      </div>
      {needsReport && settings && !settings.uses_web && (
        <p className="hint">Web search is off, because the server has no search key.</p>
      )}
      {needsReport && (
        <p className="hint">If you go on without an audited annual report, that red flag goes in the report.</p>
      )}
    </div>
  )
}
