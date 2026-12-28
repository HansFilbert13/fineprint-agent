import { useRef, useState } from 'react'
import type { OutputFile, OutputKind, Research } from '@/lib/types'
import DesignPicker from './DesignPicker'
import OutputEditor from './OutputEditor'
import OutputViewer from './OutputViewer'
import RatioList from './RatioList'
import Working from './Working'

const ABOUT = {
  memo: 'Word file with every finding, its quotes and what was not checked',
  slides: 'PowerPoint deck for the credit meeting',
  report: 'The memo could not be made, so here are the findings in a simple file',
}

type Props = {
  research: Research
  output: OutputFile | null // the file that is open
  onView: (output: OutputFile | null) => void
  onMake: (kind: OutputKind) => Promise<void>
  onDesign: (design: string) => Promise<void>
  onSaveEdit: (file: OutputFile, content: Blob) => Promise<void> // throws if it is not saved
  onUndoEdit: (file: OutputFile) => Promise<void>
}

const MAKE: Record<OutputKind, string> = { memo: 'Make the memo', slides: 'Make the slides' }

/** The right panel: the ratios, then the files to view or take away, then how they look. */
export default function StudioPanel({ research, output, onView, onMake, onDesign, onSaveEdit, onUndoEdit }: Props) {
  const [making, setMaking] = useState<OutputKind | null>(null)
  const { files, outputs } = research
  // Not for the plain report, or for files from before there were designs.
  const hasDesign = files.some((file) => file.file_name.includes(research.design))
  const hasRatios = Boolean(research.ratios?.length) || Object.keys(research.measures).length > 0
  const canScroll = hasRatios && files.length > 0
  const panel = useRef<HTMLElement>(null)
  const outputsRef = useRef<HTMLDivElement>(null)
  const [isDown, setIsDown] = useState(false)
  const [isEditing, setIsEditing] = useState(false)
  const missing = (['memo', 'slides'] as const).filter((kind) => !files.some((file) => file.kind === kind))
  const wanted = outputs.length === 2 ? 'memo and slides appear' : `${outputs[0]} ${outputs[0] === 'memo' ? 'appears' : 'appear'}`

  /** Down means that the memo and the slides are in view, so the button goes back up. */
  function look() {
    const [box, target] = [panel.current, outputsRef.current]
    if (!box || !target) return
    const isAtEnd = box.scrollHeight - box.scrollTop - box.clientHeight < 24
    setIsDown(isAtEnd || target.offsetTop - box.scrollTop < box.clientHeight / 3)
  }

  function jump() {
    if (isDown) panel.current?.scrollTo({ top: 0, behavior: 'smooth' })
    else outputsRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  async function make(kind: OutputKind) {
    setMaking(kind)
    await onMake(kind)
    setMaking(null)
  }

  if (output) {
    return (
      <section className="panel" aria-label={output.name}>
        <OutputViewer
          key={output.url}
          file={output}
          onClose={() => onView(null)}
          onEdit={() => setIsEditing(true)}
          onUndo={() => onUndoEdit(output)}
        />
        {isEditing && (
          <OutputEditor file={output} onSave={(content) => onSaveEdit(output, content)} onClose={() => setIsEditing(false)} />
        )}
      </section>
    )
  }

  return (
    <section className="panel" aria-labelledby="studio" ref={panel} onScroll={look}>
      <h2 id="studio">Studio</h2>
      <RatioList research={research} />

      <div className="outputs" ref={outputsRef}>
        {hasRatios && <h3>Memo and slides</h3>}
        {files.length === 0 && <p className="hint">The {wanted} here when the review is done.</p>}
        {files.map((file) => (
          <div className="output" key={file.url}>
            <h4>
              {file.name} {file.is_edited && <span className="tag">Edited by you</span>}
            </h4>
            <p>{ABOUT[file.kind]}</p>
            <div className="actions">
              <button className="quiet" aria-label={`View ${file.name}`} onClick={() => onView(file)}>
                View
              </button>
              <a className="button" aria-label={`Download ${file.name}`} href={file.url} download>
                Download
              </a>
            </div>
          </div>
        ))}
        {research.status === 'done' &&
          missing.map((kind) =>
            making === kind ? (
              <Working key={kind}>{kind === 'memo' ? 'Making the memo…' : 'Making the slides…'}</Working>
            ) : (
              <button key={kind} className="quiet make" disabled={making !== null} onClick={() => make(kind)}>
                {MAKE[kind]}
              </button>
            ),
          )}
        {files.length > 0 && (
          <DesignPicker
            chosen={hasDesign ? research.design : ''}
            onChoose={onDesign}
            note={
              files.some((file) => file.is_edited)
                ? 'Your edits belong to this design. Another design shows the original words, and your edits are here again when you come back.'
                : undefined
            }
          />
        )}
      </div>

      {canScroll && (
        <button className="jump" onClick={jump}>
          {/* The key makes the new words fade in. */}
          <span key={String(isDown)}>{isDown ? 'Back to the top' : 'Scroll down for memo/PPT output'}</span>
          <span className={isDown ? 'jump-arrow up' : 'jump-arrow'} aria-hidden="true">
            ↓
          </span>
        </button>
      )}
    </section>
  )
}
