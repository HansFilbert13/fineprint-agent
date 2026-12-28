import dynamic from 'next/dynamic'
import { useState } from 'react'
import type { Citation, DocumentInfo, Research, Settings } from '@/lib/types'
import { count } from '@/lib/words'
import FileIcon from './FileIcon'
import Notes from './Notes'
import ReportFinder from './ReportFinder'
import UploadButton from './UploadButton'
import Window from './Window'
import Working from './Working'

// The PDF reader is large, so it is loaded only when a file is opened. It needs
// a browser, so Next.js must not run it on the server.
const DocumentViewer = dynamic(() => import('./DocumentViewer'), {
  ssr: false,
  loading: () => <Working>Opening the document…</Working>,
})

type Props = {
  research: Research
  settings: Settings | null
  citation: Citation | null
  onUpload: (files: File[]) => Promise<void>
  onSearch: (company: string) => Promise<void>
  onAddReport: (url: string) => Promise<void>
  onRemove: (docId: string) => Promise<void>
  onExample: () => Promise<void>
  onOpen: (citation: Citation | null) => void
}

export default function SourcePanel(props: Props) {
  const { research, settings, citation, onUpload, onSearch, onAddReport, onRemove, onExample, onOpen } = props
  const [refused, setRefused] = useState('') // the file somebody tried to remove too late
  const [removing, setRemoving] = useState('')
  const [isAdding, setIsAdding] = useState(false)
  const [isFinding, setIsFinding] = useState(false) // the window to search the web
  const { documents, is_example: isExample } = research
  const isWorking = research.status === 'running' || research.status === 'writing'
  const isReviewed = research.status === 'waiting_for_review' || research.status === 'done'
  const canAdd = !isWorking && !isExample
  // The findings quote these files, so they must stay.
  const isUsed = (docId: string) => isWorking || (isReviewed && !research.new_files.includes(docId))
  const webPages = citedPages(research)

  async function remove(docId: string) {
    if (isUsed(docId)) return setRefused(docId)
    setRemoving(docId)
    await onRemove(docId)
    setRemoving('')
  }

  async function add(action: () => Promise<void>) {
    setIsAdding(true)
    await action()
    setIsAdding(false)
  }

  if (citation) {
    const pages = documents.find((doc) => doc.doc_id === citation.source_id)?.pages ?? 1
    return (
      <section className="panel" aria-label="Source document">
        <DocumentViewer
          key={`${citation.source_id} ${citation.locator} ${citation.quote}`}
          researchId={research.id}
          citation={citation}
          pages={pages}
          onClose={() => onOpen(null)}
        />
      </section>
    )
  }

  return (
    <section className="panel" aria-labelledby="sources">
      <h2 id="sources">Sources</h2>

      {documents.length === 0 && <p className="hint">Add the loan application and the audited annual report.</p>}
      <ul className="files">
        {documents.map((doc) => (
          <li key={doc.doc_id} className="file-row">
            <button className="file" onClick={() => onOpen(firstPage(doc))}>
              <FileIcon name={doc.name} />
              <span>
                {doc.name}
                {doc.pages ? <small>{about(doc, research)}</small> : <small className="unread">Could not be opened</small>}
              </span>
            </button>
            {/* The example company's files are shared, so they always stay. */}
            {!isExample && (
              <button
                className="remove-file"
                aria-label={`Remove ${doc.name}`}
                aria-disabled={isUsed(doc.doc_id)}
                disabled={removing !== ''}
                onClick={() => remove(doc.doc_id)}
              >
                <CrossIcon />
              </button>
            )}
          </li>
        ))}
      </ul>
      <div className={refused && 'refused'}>
        <p role="status">
          {refused &&
            `${refused} is used in this review, so it cannot be removed. You can add more files and check again.`}
        </p>
        {refused && (
          <button aria-label="Close this message" onClick={() => setRefused('')}>
            <CrossIcon />
          </button>
        )}
      </div>

      {canAdd && !isAdding && (
        <div className="stack">
          <UploadButton onFiles={(files) => add(() => onUpload(files))}>
            {documents.length ? 'Add more files' : 'Upload files'}
          </UploadButton>
          {documents.length > 0 && settings?.uses_web && (
            <button className="quiet" onClick={() => setIsFinding(true)}>
              Find the annual report online
            </button>
          )}
          {documents.length === 0 && (
            <button className="quiet" onClick={() => add(onExample)}>
              Use the example company
            </button>
          )}
        </div>
      )}

      {isFinding && (
        <Window title="Find the annual report" onClose={() => setIsFinding(false)}>
          <ReportFinder
            research={research}
            onSearch={onSearch}
            onAdd={async (url) => {
              await onAddReport(url)
              setIsFinding(false)
            }}
          />
        </Window>
      )}

      {webPages.length > 0 && (
        <>
          <h3>Web pages the agent used</h3>
          <ul className="files">
            {webPages.map((page) => (
              <li key={page.source_id} className="file-row">
                <button className="file" onClick={() => onOpen(page)}>
                  <span>
                    {page.locator}
                    <small>{new URL(page.source_id).hostname}</small>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </>
      )}

      {isAdding && <Working>Adding and reading the files…</Working>}

      <Notes notes={{ ...research.ignored, ...research.not_checked }} />
    </section>
  )
}

function CrossIcon() {
  return (
    <svg className="cross" width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">
      <path d="M1.5 1.5l9 9M10.5 1.5l-9 9" />
    </svg>
  )
}

/** "28 pages · From the web · New" */
function about(doc: DocumentInfo, { web_files, new_files }: Research): string {
  return [count(doc.pages, 'page'), web_files[doc.doc_id] && 'From the web', new_files.includes(doc.doc_id) && 'Not checked yet']
    .filter(Boolean)
    .join(' · ')
}

/** Each web page that a claim or a finding quotes, once. */
function citedPages({ claims, findings }: Research): Citation[] {
  const quoted = [...claims.flatMap((claim) => claim.evidence.map(({ citation }) => citation)), ...findings.flatMap((f) => f.citations)]
  return [...new Map(quoted.filter(({ kind }) => kind === 'web').map((page) => [page.source_id, page])).values()]
}

/** Opening a file from the list shows page 1 with nothing highlighted. */
function firstPage(doc: DocumentInfo): Citation {
  return {
    source_id: doc.doc_id,
    kind: 'upload',
    locator: 'p.1',
    quote: '',
    tier: null,
    retrieved_at: '',
    snapshot_path: null,
  }
}
