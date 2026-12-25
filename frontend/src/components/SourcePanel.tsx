import dynamic from 'next/dynamic'
import type { Case, Citation, DocumentInfo } from '@/lib/types'
import { count, readable } from '@/lib/words'
import FileIcon from './FileIcon'

// The PDF reader is large, so it is loaded only when a file is opened. It needs
// a browser, so Next.js must not run it on the server.
const DocumentViewer = dynamic(() => import('./DocumentViewer'), {
  ssr: false,
  loading: () => <p className="hint">Opening the document…</p>,
})

const REMOVED = 'removed by the reviewer: ' // written by the agent before a removed claim

type Props = {
  borrower: Case | null
  notChecked: Record<string, string>
  citation: Citation | null
  isLocked: boolean // a run has started, so the files cannot change
  onUpload: (files: File[]) => void
  onExample: () => void
  onOpen: (citation: Citation | null) => void
}

export default function SourcePanel(props: Props) {
  const { borrower, notChecked, citation, isLocked, onUpload, onExample, onOpen } = props
  const documents = borrower?.documents ?? []

  if (citation) {
    const pages = documents.find((doc) => doc.doc_id === citation.source_id)?.pages ?? 1
    return (
      <section className="panel" aria-label="Source document">
        <DocumentViewer
          key={`${citation.source_id} ${citation.locator} ${citation.quote}`}
          caseId={borrower?.case_id ?? ''}
          citation={citation}
          pages={pages}
          onClose={() => onOpen(null)}
        />
      </section>
    )
  }

  const skipped = Object.entries(notChecked)
  return (
    <section className="panel" aria-labelledby="sources">
      <h2 id="sources">Sources</h2>

      {documents.length === 0 && <p className="hint">Add the loan application and the audited annual report.</p>}
      <ul className="files">
        {documents.map((doc) => (
          <li key={doc.doc_id}>
            <button className="file" onClick={() => onOpen(firstPage(doc))}>
              <FileIcon name={doc.name} />
              <span>
                {doc.name}
                <small>{doc.pages ? count(doc.pages, 'page') : 'Could not be opened'}</small>
              </span>
            </button>
          </li>
        ))}
      </ul>

      {!isLocked && !borrower?.is_example && (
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
                if (files.length) onUpload(files)
              }}
            />
          </label>
          {documents.length === 0 && (
            <button className="quiet" onClick={onExample}>
              Use the example company
            </button>
          )}
        </div>
      )}

      {skipped.length > 0 && (
        <>
          <h3>Not checked</h3>
          <dl className="notes">
            {skipped.map(([name, reason]) => (
              <div key={name}>
                <dt>{reason.startsWith(REMOVED) ? 'Removed by the reviewer' : readable(name)}</dt>
                <dd>{reason.replace(REMOVED, '').replaceAll('_', ' ')}</dd>
              </div>
            ))}
          </dl>
        </>
      )}
    </section>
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
