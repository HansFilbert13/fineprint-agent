import dynamic from 'next/dynamic'
import { useContext, useEffect, useRef, useState } from 'react'
import { Titles } from '@/lib/titles'
import type { Citation, DocumentInfo, Research, Settings } from '@/lib/types'
import { count } from '@/lib/words'
import FileIcon from './FileIcon'
import Notes from './Notes'
import ReportFinder from './ReportFinder'
import UploadButton from './UploadButton'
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
  isFinding: boolean // the search results fill the panel
  asked: number // goes up when the middle panel leads here
  onUpload: (files: File[]) => Promise<void>
  onSearch: (company: string) => Promise<boolean>
  onAddReports: (urls: string[]) => Promise<Record<string, string>>
  onFinding: (isFinding: boolean) => void
  onRemove: (docId: string) => Promise<void>
  onExample: () => Promise<void>
  onOpen: (citation: Citation | null) => void
}

export default function SourcePanel(props: Props) {
  const { research, settings, citation, isFinding, asked } = props
  const { onUpload, onSearch, onAddReports, onFinding, onRemove, onExample, onOpen } = props
  const panel = useRef<HTMLElement>(null)
  const [refused, setRefused] = useState('') // the file somebody tried to remove too late
  const [removing, setRemoving] = useState('')
  const [isAdding, setIsAdding] = useState(false)
  const titles = useContext(Titles)
  const { documents, is_example: isExample } = research
  const isWorking = research.status === 'running' || research.status === 'writing'
  const isReviewed = research.status === 'waiting_for_review' || research.status === 'done'
  const canAdd = !isWorking && !isExample
  // The findings quote these files, so they must stay.
  const isUsed = (docId: string) => isWorking || (isReviewed && !research.new_files.includes(docId))
  const webPages = citedPages(research)

  // The search if there is one, or else the button to upload. Its outline shows where to go.
  useEffect(() => {
    if (!asked) return
    const find = (place: string) => panel.current?.querySelector<HTMLInputElement>(place)
    ;(find('.search input') ?? find('.upload input'))?.focus()
  }, [asked])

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
    <section className="panel" aria-labelledby="sources" ref={panel}>
      <h2 id="sources">Sources</h2>

      {canAdd && (
        <>
          {!isAdding && (
            <div className="upload">
              <UploadButton onFiles={(files) => add(() => onUpload(files))}>Upload sources</UploadButton>
            </div>
          )}
          {isAdding && <Working>Adding and reading the files…</Working>}
          {settings?.uses_web && (
            <ReportFinder
              research={research}
              isWide={isFinding}
              onWide={onFinding}
              onSearch={onSearch}
              onAdd={onAddReports}
            />
          )}
        </>
      )}

      {documents.length === 0 && <p className="hint">Add the loan application and the audited annual report.</p>}
      <ul className="files">
        {documents.map((doc) => (
          <li key={doc.doc_id} className="file-row">
            <button className="file" onClick={() => onOpen(firstPage(doc))}>
              <FileIcon name={doc.name} />
              <span>
                <span className="file-name">{titles[doc.doc_id] ?? doc.name}</span>
                {doc.pages ? <small>{about(doc, research)}</small> : <small className="unread">Could not be opened</small>}
              </span>
            </button>
            {/* The example company's files are shared, so they always stay. */}
            {!isExample && (
              <button
                className="remove-file"
                aria-label={`Remove ${titles[doc.doc_id] ?? doc.name}`}
                aria-disabled={isUsed(doc.doc_id)}
                disabled={removing !== ''}
                onClick={() => remove(doc.doc_id)}
              >
                <CrossIcon />
              </button>
            )}
            {/* Shown while the file is pointed at, because the list cuts a long name off. */}
            <p className="full-name" id={`name-${doc.doc_id}`} role="tooltip">
              {titles[doc.doc_id] ?? doc.name}
              {titles[doc.doc_id] && <small>{doc.name}</small>}
            </p>
          </li>
        ))}
      </ul>
      <div className={refused && 'refused'}>
        <p role="status">
          {refused &&
            `${titles[refused] ?? refused} is used in this review, so it cannot be removed. You can add more files and check again.`}
        </p>
        {refused && (
          <button aria-label="Close this message" onClick={() => setRefused('')}>
            <CrossIcon />
          </button>
        )}
      </div>

      {canAdd && !isAdding && documents.length === 0 && (
        <div className="stack">
          <button className="quiet" onClick={() => add(onExample)}>
            Use the example company
          </button>
        </div>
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
