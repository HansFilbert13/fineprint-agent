import type { OutputFile, Run } from '@/lib/types'
import OutputViewer from './OutputViewer'

const ABOUT = {
  memo: 'Word file with every finding, its quotes and what was not checked',
  slides: 'PowerPoint deck for the credit meeting',
  report: 'The memo could not be made, so here are the findings in a simple file',
}

type Props = {
  run: Run | null
  output: OutputFile | null // the file that is open
  onView: (output: OutputFile | null) => void
}

/** The right panel: files to view or take away, and ratios nobody judges. */
export default function StudioPanel({ run, output, onView }: Props) {
  const files = run?.files ?? []
  const measures = Object.entries(run?.measures ?? {})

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
      {files.length === 0 && <p className="hint">The memo and slides appear here when the review is done.</p>}
      {files.map((file) => (
        <div className="output" key={file.url}>
          <h3>{file.name}</h3>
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

      {measures.length > 0 && (
        <>
          <h3>Extra ratios</h3>
          <p className="hint">Shown without a judgement, because we found no trusted limit for them.</p>
          <dl className="ratios">
            {measures.map(([name, value]) => {
              const [title, how] = name.split(' (')
              const [now, before] = value.split(', last year ')
              return (
                <div key={name}>
                  <dt>
                    {title}
                    {how && <small>{how.replace(/\)$/, '')}</small>}
                  </dt>
                  <dd>
                    {now}
                    {before && <small>last year {before}</small>}
                  </dd>
                </div>
              )
            })}
          </dl>
        </>
      )}
    </section>
  )
}
