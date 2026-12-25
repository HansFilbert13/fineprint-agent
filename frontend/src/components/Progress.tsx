type Props = {
  activity: string[]
  isWriting: boolean
}

/** What the agent is doing, newest first, so nothing it did is hidden. */
export default function Progress({ activity, isWriting }: Props) {
  const steps = activity.map((text, index) => ({ text, number: index + 1 })).reverse()
  return (
    <>
      <h2 role="status">{isWriting ? 'Writing the findings' : 'Checking the documents'}</h2>
      <p className="hint">This usually takes a minute or two.</p>
      <ol className="activity">
        {steps.map(({ text, number }) => (
          <li key={number}>
            <span>{number}</span>
            {text}
          </li>
        ))}
      </ol>
    </>
  )
}
