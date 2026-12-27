import type { Step } from '@/lib/types'
import Working from './Working'

type Props = {
  latest: Step | undefined
  isWriting: boolean
}

/** What the agent is doing now. The log below it has every step. */
export default function Progress({ latest, isWriting }: Props) {
  return (
    <>
      <Working isLarge>{isWriting ? 'Writing the findings' : 'Checking the documents'}</Working>
      <p className="hint">This usually takes a minute or two.</p>
      {latest && <p className="latest" key={latest.text}>{latest.text}</p>}
    </>
  )
}
