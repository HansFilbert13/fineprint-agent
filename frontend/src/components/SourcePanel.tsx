import dynamic from 'next/dynamic'
import { useState } from 'react'
import type { Citation, DocumentInfo, Research } from '@/lib/types'
import { count } from '@/lib/words'
import FileIcon from './FileIcon'
import Notes from './Notes'
import Working from './Working'

// The PDF reader is large, so it is loaded only when a file is opened. It needs
// a browser, so Next.js must not run it on the server.
const DocumentViewer = dynamic(() => import('./DocumentViewer'), {
  ssr: false,
  loading: () => <Working>Opening the document…</Working>,
})

type Props = {
  research: Research
  citation: Citation | null
  onUpload: (files: File[]) => Promise<void>
  onRemove: (docId: string) => Promise<void>
  onExample: () => Promise<void>
  onOpen: (citation: Citation | null) => void
}

export default function SourcePanel({ research, citation, onUpload, onRemove, onExample, onOpen }: Props) {
  const [refused, setRefused] = useState('') // the file somebody tried to remove too late
  const [removing, setRemoving] = useState('')
  const [isAdding, setIsAdding] = useState(false)
  const { documents, is_example: isExample } = research
  const hasStarted = research.status !== 'not_started'
  const canAdd = !hasStarted && !isExample

  async function remove(docId: string) {
    if (hasStarted) return setRefused(docId)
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
                {doc.pages ? <small>{count(doc.pages, 'page')}</small> : <small className="unread">Could not be opened</small>}
              </span>
            </button>
            {/* The example company's files are shared, so they always stay. */}
            {!isExample && (
              <button
                className="remove-file"
                aria-label={`Remove ${doc.name}`}
                aria-disabled={hasStarted}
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
            `${refused} is used in this review, so it cannot be removed. Create a new research to use other files.`}
        </p>
        {refused && (
          <button aria-label="Close this message" onClick={() => setRefused('')}>
            <CrossIcon />
          </button>
        )}
      </div>

      {canAdd && !isAdding && (
        <div className="stack">
          <label className="button">
            {documents.length ? 'Add more files' : 'Upload files'}
            <input
              type="file"
              multiple
              accept=".pdf,.docx,.xlsx,.xlsm,.csv,.txt"
              onChange={(event) => {
                const files = [...(event.target.files ?? [])]
                event.target.value = '' // so the same file can be chosen again
                if (files.length) add(() => onUpload(files))
              }}
            />
          </label>
          {documents.length === 0 && (
            <button className="quiet" onClick={() => add(onExample)}>
              Use the example company
            </button>
          )}
        </div>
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
