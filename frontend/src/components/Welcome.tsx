import type { Research, Settings } from '@/lib/types'
import StartBox from './StartBox'

type Props = {
  research: Research
  settings: Settings | null // null while the server does not answer
  onStart: (maySendNames: boolean) => Promise<void>
}

/** Before the review: what it does, and who will see the files. Also after a problem, to try again. */
export default function Welcome({ research, settings, onStart }: Props) {
  const hasStopped = research.status !== 'not_started'
  return (
    <div className="welcome">
      {hasStopped ? (
        <>
          <h2>The review stopped</h2>
          <p>{research.error ?? 'The agent did not say why.'}</p>
        </>
      ) : (
        <>
          <h2>Check what a borrower says against what the documents show</h2>
          <p>
            The agent reads every file, questions its own claims and shows a quote for each one. You decide what goes in
            the report. It does not decide whether to lend.
          </p>
        </>
      )}
      <StartBox research={research} settings={settings} onStart={onStart}>
        {hasStopped ? 'Start again' : 'Check this application'}
      </StartBox>
      {research.documents.length === 0 && (
        <p className="hint">Add files on the left first, or use the example company.</p>
      )}
    </div>
  )
}
