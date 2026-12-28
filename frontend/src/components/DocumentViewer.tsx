import { useEffect, useMemo, useRef, useState } from 'react'
import 'react-pdf/dist/Page/TextLayer.css'
import { api } from '@/lib/api'
import { useTitle } from '@/lib/titles'
import { findQuote, pageNumber, type Part } from '@/lib/highlight'
import { Document, Page } from '@/lib/pdf'
import type { Citation } from '@/lib/types'
import { placeWords, readable } from '@/lib/words'
import FileIcon from './FileIcon'
import WordSource from './WordSource'
import Working from './Working'

type Props = {
  researchId: string
  citation: Citation
  pages: number
  onClose: () => void
}

/** Shows the cited page with the quote marked. */
export default function DocumentViewer({ researchId, citation, pages, onClose }: Props) {
  const citedPage = pageNumber(citation.locator) ?? 1
  const [page, setPage] = useState(citedPage)
  const [pieces, setPieces] = useState<string[]>([])
  const [width, setWidth] = useState(0)
  const frame = useRef<HTMLDivElement>(null)
  const hasScrolled = useRef(false)

  useEffect(() => {
    if (!frame.current) return
    const watcher = new ResizeObserver(([entry]) => setWidth(Math.floor(entry.contentRect.width)))
    watcher.observe(frame.current)
    return () => watcher.disconnect()
  }, [])

  const isCitedPage = page === citedPage
  const marked = useMemo(
    () => (isCitedPage ? findQuote(pieces, citation.quote) : new Map<number, Part>()),
    [pieces, citation.quote, isCitedPage],
  )
  const title = useTitle(citation.source_id)
  const url = api.documentUrl(researchId, citation.source_id)
  const isPdf = citation.source_id.toLowerCase().endsWith('.pdf')
  const isWord = citation.source_id.toLowerCase().endsWith('.docx')

  /** Scroll to the quote once, so the page does not jump back while someone reads on. */
  function showQuote() {
    const mark = frame.current?.querySelector('mark')
    if (!mark || hasScrolled.current) return
    mark.scrollIntoView({ block: 'nearest' })
    hasScrolled.current = true
  }

  function turnTo(next: number) {
    setPieces([])
    setPage(next)
  }

  return (
    <>
      <div className="viewer-top">
        {citation.kind === 'upload' && <FileIcon name={citation.source_id} />}
        <h2>
          {title}
          {title !== citation.source_id && <small>{citation.source_id}</small>}
        </h2>
        <button className="quiet" onClick={onClose}>
          Close
        </button>
      </div>

      {citation.quote && (
        <p className="quoted">
          {readable(placeWords(citation.locator))}: “{citation.quote}”
        </p>
      )}

      {citation.kind === 'web' && (
        <a href={citation.source_id} target="_blank" rel="noreferrer">
          Open the web page
        </a>
      )}
      {citation.kind === 'upload' && !isPdf && (
        <a href={url} download>
          {isWord ? 'Download' : 'Download the file to see the full text'}
        </a>
      )}
      {citation.kind === 'upload' && isWord && <WordSource url={url} quote={citation.quote} />}

      {citation.kind === 'upload' && isPdf && (
        <>
          <div className="turn">
            <button className="quiet" disabled={page <= 1} onClick={() => turnTo(page - 1)}>
              Previous
            </button>
            <span>
              Page {page} of {pages}
            </span>
            <button className="quiet" disabled={page >= pages} onClick={() => turnTo(page + 1)}>
              Next
            </button>
          </div>
          {citation.quote && isCitedPage && pieces.length > 0 && marked.size === 0 && (
            <p className="hint">We could not mark the quote on this page. Look for the words above.</p>
          )}
          <div className="paper" ref={frame}>
            {width > 0 && (
              <Document
                file={url}
                loading={<Working>Opening the document…</Working>}
                error={<p className="hint">This file could not be opened.</p>}
              >
                <Page
                  pageNumber={page}
                  width={width}
                  renderAnnotationLayer={false}
                  onGetTextSuccess={({ items }) => setPieces(items.map((item) => ('str' in item ? item.str : '')))}
                  customTextRenderer={({ str, itemIndex }) => markPart(str, marked.get(itemIndex))}
                  onRenderTextLayerSuccess={showQuote}
                />
              </Document>
            )}
          </div>
        </>
      )}
    </>
  )
}

function markPart(text: string, part: Part | undefined): string {
  if (!part) return escapeHtml(text)
  const { from, to } = part
  return `${escapeHtml(text.slice(0, from))}<mark>${escapeHtml(text.slice(from, to))}</mark>${escapeHtml(text.slice(to))}`
}

/** The words come from an uploaded file, so they must never run as HTML. */
function escapeHtml(text: string): string {
  return text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;')
}
