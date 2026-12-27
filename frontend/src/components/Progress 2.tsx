import type { Step } from '@/lib/types'

type Props = {
  latest: Step | undefined
  isWriting: boolean
}

/** What the agent is doing now. The log below it has every step. */
export default function Progress({ latest, isWriting }: Props) {
  return (
    <>
      <h2 role="status">{isWriting ? 'Writing the findings' : 'Checking the documents'}</h2>
      <p className="hint">This usually takes a minute or two.</p>
      {latest && <p className="latest">{latest.text}</p>}
    </>
  )
}
