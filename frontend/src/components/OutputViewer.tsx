import dynamic from 'next/dynamic'
import { useEffect, useRef, useState } from 'react'
import type { OutputFile } from '@/lib/types'
import FileIcon from './FileIcon'
import Working from './Working'

// It needs a browser, so Next.js must not run it on the server.
const PdfPages = dynamic(() => import('./PdfPages'), { ssr: false })

type Props = {
  file: OutputFile
  onClose: () => void
  onEdit: () => void
  onUndo: () => Promise<void>
}

/** Shows the memo or the slides. The browser draws them, so nobody needs Word or PowerPoint. */
export default function OutputViewer({ file, onClose, onEdit, onUndo }: Props) {
  const frame = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(0)
  const ending = file.file_name.split('.').pop()?.toLowerCase()
  const canEdit = file.kind !== 'report' && ending !== 'pdf' && file.url.startsWith('/api/') // not the files of the saved run

  useEffect(() => {
    if (!frame.current) return
    const watcher = new ResizeObserver(([entry]) => setWidth(Math.floor(entry.contentRect.width)))
    watcher.observe(frame.current)
    return () => watcher.disconnect()
  }, [])

  return (
    <>
      {/* Stays in sight while the file scrolls below it. */}
      <div className="viewer-top floating">
        <FileIcon name={file.file_name} />
        <h2>{file.name}</h2>
        {canEdit && (
          <button className="quiet" onClick={onEdit}>
            Edit
          </button>
        )}
        <a className="button" href={file.url} download>
          Download
        </a>
        <button className="quiet" onClick={onClose}>
          Close
        </button>
      </div>
      {canEdit && file.is_edited && <EditedNote onUndo={onUndo} />}
      {ending !== 'pdf' && (
        <p className="hint">This is a preview. Fonts, page breaks and footers can differ from the file you download.</p>
      )}
      <div className="preview" ref={frame}>
        {ending === 'pdf' && width > 0 && <PdfPages url={file.url} width={width} />}
        {ending === 'docx' && <Drawn url={file.url} draw={drawWord} width={width} />}
        {ending === 'pptx' && <Drawn url={file.url} draw={drawSlides} width={width} />}
      </div>
    </>
  )
}

/** Going back deletes the user's work, so it takes a second click. */
function EditedNote({ onUndo }: { onUndo: () => Promise<void> }) {
  const [step, setStep] = useState<'closed' | 'asking' | 'busy'>('closed')
  return (
    <div className="edited-note">
      <p>
        <strong>Edited by you.</strong> The changes were not checked against the sources.
      </p>
      {step === 'closed' && (
        <button className="quiet" onClick={() => setStep('asking')}>
          Go back to the original
        </button>
      )}
      {step === 'asking' && (
        <>
          <p>This deletes your version.</p>
          <button
            className="remove"
            onClick={async () => {
              setStep('busy')
              await onUndo()
              setStep('closed') // only seen if it did not work
            }}
          >
            Delete my version
          </button>
          <button className="quiet" onClick={() => setStep('closed')}>
            Keep it
          </button>
        </>
      )}
      {step === 'busy' && <Working>Please wait…</Working>}
    </div>
  )
}

type Draw = (content: ArrayBuffer, target: HTMLElement) => Promise<() => void> // gives back how to clean up

/** Draws a file at its own size, then scales it to fit the panel. */
function Drawn({ url, draw, width }: { url: string; draw: Draw; width: number }) {
  const paper = useRef<HTMLDivElement>(null)
  const [state, setState] = useState<'opening' | 'open' | 'failed'>('opening')
  const [fullWidth, setFullWidth] = useState(0)

  useEffect(() => {
    // A new box each time, so a file that finishes late cannot draw over another one.
    const box = document.createElement('div')
    paper.current?.replaceChildren(box)
    let cleanUp = () => {}
    let closed = false

    async function open() {
      const response = await fetch(url)
      if (!response.ok) throw new Error('The file is gone.')
      const done = await draw(await response.arrayBuffer(), box)
      if (closed) return done()
      cleanUp = done
      setFullWidth(box.scrollWidth)
      setState('open')
    }
    open().catch(() => !closed && setState('failed'))

    return () => {
      closed = true
      cleanUp()
      box.remove()
    }
  }, [url, draw])

  return (
    <>
      {state === 'opening' && <Working>Opening the file…</Working>}
      {state === 'failed' && <p className="hint">This file could not be opened. Download it instead.</p>}
      <div
        ref={paper}
        className="drawn"
        style={{ zoom: fullWidth && width ? width / fullWidth : 1, visibility: state === 'open' ? 'visible' : 'hidden' }}
      />
    </>
  )
}

// Both readers are large, so they are loaded only when a file is viewed.

async function drawWord(content: ArrayBuffer, target: HTMLElement) {
  const { renderAsync } = await import('docx-preview')
  // The reader cannot fill in page numbers, so globals.css hides the words of the footer. One design has a photo there.
  await renderAsync(content, target, undefined, { inWrapper: false, renderAltChunks: false })
  return () => {}
}

const SLIDE_WIDTH = 960

async function drawSlides(content: ArrayBuffer, target: HTMLElement) {
  const { PptxViewer, RECOMMENDED_ZIP_LIMITS } = await import('@aiden0z/pptx-renderer')
  target.style.width = `${SLIDE_WIDTH}px`
  const viewer = await PptxViewer.open(content, target, {
    width: SLIDE_WIDTH,
    zipLimits: RECOMMENDED_ZIP_LIMITS,
    externalMedia: 'block',
    pdfjs: false,
  })
  return () => viewer.destroy()
}
