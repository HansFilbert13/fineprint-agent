import { calculated, pieces } from '@/lib/explain'

type Props = {
  text: string
  isLarge?: boolean
}

/** What the agent says, with the figures in bold and the main point marked. */
export default function Explained({ text, isLarge }: Props) {
  const found = calculated(text)
  if (!found) {
    return (
      <p className={isLarge ? 'explained large' : 'explained'}>
        <Marked text={text} />
      </p>
    )
  }
  return (
    <div className={isLarge ? 'explained large' : 'explained'}>
      <p>
        <strong>{found.title}:</strong>{' '}
        <mark>
          <strong>{found.result}</strong>
        </mark>
        , flagged when {found.limit}
      </p>
      <dl className="figures">
        {found.figures.map(({ name, value }) => (
          <div key={name}>
            <dt>{name}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      {found.note && <p className="explained-note">{found.note}</p>}
    </div>
  )
}

/** The same marks inside another line. */
export function Marked({ text }: { text: string }) {
  return pieces(text).map(({ text: words, isFigure, isPoint }, index) => {
    const inside = isFigure ? <strong>{words}</strong> : words
    return isPoint ? <mark key={index}>{inside}</mark> : <span key={index}>{inside}</span>
  })
}
