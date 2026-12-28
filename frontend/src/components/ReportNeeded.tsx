import { useState } from 'react'
import type { Research, Settings } from '@/lib/types'
import ReportFinder from './ReportFinder'
import UploadButton from './UploadButton'
import Working from './Working'

type Props = {
  research: Research
  settings: Settings | null
  onUpload: (files: File[]) => Promise<void>
  onSearch: (company: string) => Promise<void>
  onAdd: (url: string) => Promise<void>
  onSkip: () => Promise<void>
}

/** There is no audited annual report, so ask for it before the model is used. */
export default function ReportNeeded({ research, settings, onUpload, onSearch, onAdd, onSkip }: Props) {
  const [isSearching, setIsSearching] = useState(research.reports !== null)
  const [isBusy, setIsBusy] = useState(false)

  async function wait(action: () => Promise<void>) {
    setIsBusy(true)
    await action()
    setIsBusy(false)
  }

  return (
    <div className="welcome">
      <p className="tags">
        <span className="tag high">Red flag</span>
      </p>
      <h2>There is no audited annual report</h2>
      <p>
        Without it, the agent cannot check what the borrower says against audited figures. Do you have the
        borrower&apos;s audited annual report?
      </p>
      {isBusy ? (
        <Working>Please wait…</Working>
      ) : (
        <div className="actions">
          <UploadButton onFiles={(files) => wait(() => onUpload(files))}>Yes, upload it</UploadButton>
          {settings?.uses_web && !isSearching && (
            <button className="quiet" onClick={() => setIsSearching(true)}>
              No, search the web
            </button>
          )}
          <button className="quiet" onClick={() => wait(onSkip)}>
            Go on without it
          </button>
        </div>
      )}
      {settings && !settings.uses_web && <p className="hint">Web search is off, because the server has no search key.</p>}
      {isSearching && <ReportFinder research={research} onSearch={onSearch} onAdd={onAdd} />}
      <p className="hint">If you go on without it, this red flag goes in the report.</p>
    </div>
  )
}
