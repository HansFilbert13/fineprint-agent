import { api } from '@/lib/api'
import type { Run } from '@/lib/types'

const ABOUT = {
  memo: 'Word file with every finding, its quotes and what was not checked',
  slides: 'PowerPoint deck for the credit meeting',
}

/** The right panel: files to take away, and ratios nobody judges. */
export default function StudioPanel({ run }: { run: Run | null }) {
  const files = run?.files ?? []
  const measures = Object.entries(run?.measures ?? {})

  return (
    <section className="panel" aria-labelledby="studio">
      <h2 id="studio">Studio</h2>
      {files.length === 0 && <p className="hint">The memo and slides appear here when the review is done.</p>}
      {files.map((file) => (
        <div className="output" key={file.kind}>
          <h3>{file.name}</h3>
          <p>{ABOUT[file.kind]}</p>
          <a className="button" href={file.url} download>
            Download
          </a>
        </div>
      ))}
      {files.length > 0 && api.isSample && (
        <p className="hint">These sample files include every claim, also the ones you removed.</p>
      )}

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
