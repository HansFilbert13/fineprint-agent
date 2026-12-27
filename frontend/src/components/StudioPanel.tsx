import { useRef, useState } from 'react'
import type { OutputFile, OutputKind, Research } from '@/lib/types'
import DesignPicker from './DesignPicker'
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
}

const MAKE: Record<OutputKind, string> = { memo: 'Make the memo', slides: 'Make the slides' }

/** The right panel: the ratios, then the files to view or take away, then how they look. */
export default function StudioPanel({ research, output, onView, onMake, onDesign }: Props) {
  const [making, setMaking] = useState<OutputKind | null>(null)
  const { files, outputs } = research
  // Not for the plain report, or for files from before there were designs.
  const hasDesign = files.some((file) => file.file_name.includes(research.design))
  const hasRatios = Boolean(research.ratios?.length) || Object.keys(research.measures).length > 0
  const canScroll = hasRatios && files.length > 0
  const outputsRef = useRef<HTMLDivElement>(null)
  const missing = (['memo', 'slides'] as const).filter((kind) => !files.some((file) => file.kind === kind))
  const wanted = outputs.length === 2 ? 'memo and slides appear' : `${outputs[0]} ${outputs[0] === 'memo' ? 'appears' : 'appear'}`

  async function make(kind: OutputKind) {
    setMaking(kind)
    await onMake(kind)
    setMaking(null)
  }

  if (output) {
    return (
      <section className="panel" aria-label={output.name}>
        <OutputViewer key={output.url} file={output} onClose={() => onView(null)} />
      </section>
    )
  }

  return (
    <section className="panel" aria-labelledby="studio">
      <h2 id="studio">Studio</h2>
      {canScroll && (
        <button className="scroll-down" onClick={() => outputsRef.current?.scrollIntoView({ behavior: 'smooth' })}>
          Scroll down for memo/PPT output
          <span aria-hidden="true">↓</span>
        </button>
      )}
      <RatioList research={research} />

      <div className="outputs" ref={outputsRef}>
        {hasRatios && <h3>Memo and slides</h3>}
        {files.length === 0 && <p className="hint">The {wanted} here when the review is done.</p>}
        {files.map((file) => (
          <div className="output" key={file.url}>
            <h4>{file.name}</h4>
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
        {files.length > 0 && <DesignPicker chosen={hasDesign ? research.design : ''} onChoose={onDesign} />}
      </div>
    </section>
  )
}
