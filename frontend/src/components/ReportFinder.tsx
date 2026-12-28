import { useState, type FormEvent } from 'react'
import type { FoundReport, Research } from '@/lib/types'
import { count } from '@/lib/words'
import FileIcon from './FileIcon'
import Working from './Working'

const FEW = 3 // results in the small card

type Props = {
  research: Research
  isWide: boolean // the whole list, in a wider panel
  onWide: (isWide: boolean) => void
  onSearch: (company: string) => Promise<boolean> // false: it did not work
  onAdd: (urls: string[]) => Promise<Record<string, string>> // why a report could not be added, by address
}

/** Searches the web for a company's annual report. Nothing is added until the user picks a result. */
export default function ReportFinder({ research, isWide, onWide, onSearch, onAdd }: Props) {
  const added = Object.values(research.web_files)
  const [typed, setTyped] = useState<string | null>(null) // null: still the name that code found
  const [busy, setBusy] = useState('') // what it is doing now
  const [isOpen, setIsOpen] = useState(added.length === 0) // the results of an earlier search
  const [picked, setPicked] = useState<string[]>([])
  const [failed, setFailed] = useState<Record<string, string>>({})
  const [hint, setHint] = useState('')
  const company = typed ?? research.borrower
  const reports = research.reports?.filter((report) => !added.includes(report.url)) ?? null

  function close() {
    setIsOpen(false)
    setPicked([])
    setFailed({})
    setHint('')
    if (isWide) onWide(false)
  }

  async function search(event: FormEvent) {
    event.preventDefault()
    if (company.trim().length < 2) return setHint('Type the company name first.')
    close()
    setBusy('Searching the web…')
    const hasWorked = await onSearch(company)
    setBusy('')
    setIsOpen(hasWorked) // or the older results would look like the answer
  }

  async function add() {
    if (picked.length === 0) return setHint('Tick a report first.')
    setHint('')
    setBusy(`Downloading and reading ${count(picked.length, 'report')}…`)
    const problems = await onAdd(picked)
    setBusy('')
    if (Object.keys(problems).length === 0) return close()
    setPicked([])
    setFailed(problems)
  }

  function tick(url: string) {
    setHint('')
    setPicked(picked.includes(url) ? picked.filter((other) => other !== url) : [...picked, url])
  }

  return (
    <div className="finder">
      <form className="search" onSubmit={search}>
        <input
          aria-label="Company name, to find its annual report on the web"
          placeholder="Company, to find its annual report"
          value={company}
          maxLength={100}
          autoComplete="off"
          disabled={busy !== ''}
          onChange={(event) => {
            setTyped(event.target.value)
            setHint('')
          }}
        />
        <div>
          <small>Sent to a web search service</small>
          <button aria-label="Search the web" disabled={busy !== ''}>
            <Arrow />
          </button>
        </div>
      </form>

      {busy && <Working>{busy}</Working>}
      {!busy && !(isOpen && reports?.length) && hint && (
        <p className="problem" role="alert">
          {hint}
        </p>
      )}
      {!busy && isOpen && research.reports?.length === 0 && (
        <p className="hint" role="status">
          No annual report was found for this name. Most private companies do not publish one, so ask the borrower for it.
        </p>
      )}

      {!busy && isOpen && reports && reports.length > 0 && (
        <section className="results" aria-label="Search results">
          <header>
            <h3>{count(reports.length, 'result')}</h3>
            <button
              className="plain"
              aria-label={isWide ? 'Make the list small again' : 'Show the full list'}
              aria-expanded={isWide}
              onClick={() => onWide(!isWide)}
            >
              <Resize isWide={isWide} />
            </button>
          </header>
          {isWide && <p className="hint">Check that it is the right company and year before you add it.</p>}

          <ul>
            {(isWide ? reports : reports.slice(0, FEW)).map((report) => (
              <Result
                key={report.url}
                report={report}
                isPicked={picked.includes(report.url)}
                problem={failed[report.url]}
                onTick={() => tick(report.url)}
              />
            ))}
          </ul>
          {!isWide && reports.length > FEW && (
            <button className="plain" onClick={() => onWide(true)}>
              {count(reports.length - FEW, 'more result')}
            </button>
          )}

          <footer>
            <small role="status">{hint || `${picked.length} selected`}</small>
            <button className="plain" onClick={close}>
              Clear
            </button>
            {reports.some((report) => report.is_file) && (
              <button className="main" onClick={add}>
                Add
              </button>
            )}
          </footer>
        </section>
      )}
    </div>
  )
}

type ResultProps = {
  report: FoundReport
  isPicked: boolean
  problem?: string // why it could not be added
  onTick: () => void
}

function Result({ report, isPicked, problem, onTick }: ResultProps) {
  const { url, title, site, is_file: isFile } = report
  return (
    <li>
      <label>
        <FileIcon name={isFile ? 'report.pdf' : 'page'} />
        <span>{title}</span>
        {isFile && <input type="checkbox" checked={isPicked} onChange={onTick} />}
      </label>
      <small>
        <a href={url} target="_blank" rel="noreferrer" aria-label={`Open ${title} on ${site}, in a new tab`}>
          {site} ↗
        </a>
        {!isFile && ' A web page. Open it, save the report and upload it.'}
      </small>
      {problem && (
        <p className="problem" role="alert">
          Not added: {problem}
        </p>
      )}
    </li>
  )
}

function Arrow() {
  return (
    <svg className="line-icon" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
      <path d="M2 8h12M9 3l5 5-5 5" />
    </svg>
  )
}

function Resize({ isWide }: { isWide: boolean }) {
  return (
    <svg className="line-icon" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
      <path d={isWide ? 'M14 2L9 7M9 3v4h4M2 14l5-5M3 9h4v4' : 'M9 7l5-5M10 2h4v4M7 9l-5 5M2 10v4h4'} />
    </svg>
  )
}
