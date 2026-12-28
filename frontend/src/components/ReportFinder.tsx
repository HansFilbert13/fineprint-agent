import { useState, type FormEvent } from 'react'
import type { Research } from '@/lib/types'
import Working from './Working'

type Props = {
  research: Research
  onSearch: (company: string) => Promise<void>
  onAdd: (url: string) => Promise<void>
}

/** Searches the web for the annual report. Nothing is added until the user picks a result. */
export default function ReportFinder({ research, onSearch, onAdd }: Props) {
  const [company, setCompany] = useState(research.borrower)
  const [busy, setBusy] = useState('') // what it is doing now
  const { reports } = research

  async function search(event: FormEvent) {
    event.preventDefault()
    setBusy('Searching the web…')
    await onSearch(company)
    setBusy('')
  }

  async function add(url: string) {
    setBusy('Downloading and reading the report…')
    await onAdd(url)
    setBusy('')
  }

  return (
    <div className="finder">
      <form onSubmit={search}>
        <label className="field-name" htmlFor="company">
          Company name
        </label>
        <div className="ask-row">
          <input
            id="company"
            className="field"
            value={company}
            minLength={2}
            maxLength={100}
            autoComplete="off"
            onChange={(event) => setCompany(event.target.value)}
          />
          <button className="main" disabled={busy !== '' || company.trim().length < 2}>
            Search
          </button>
        </div>
        <p className="hint">This name is sent to the web search service.</p>
      </form>

      {busy && <Working>{busy}</Working>}

      {!busy && reports && reports.length === 0 && (
        <p role="status">
          No annual report was found for this name. Most private companies do not publish one, so ask the borrower for it.
        </p>
      )}
      {!busy && reports && reports.length > 0 && (
        <>
          <p className="hint">Check that it is the right company and year before you add it.</p>
          <ul className="found">
            {reports.map((report) => (
              <li key={report.url}>
                <a href={report.url} target="_blank" rel="noreferrer">
                  {report.title}
                </a>
                <small>{report.site}</small>
                {report.is_file ? (
                  <button className="quiet" aria-label={`Use ${report.title}`} onClick={() => add(report.url)}>
                    Use this report
                  </button>
                ) : (
                  <small>A web page. Open it, save the report and upload it.</small>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  )
}
