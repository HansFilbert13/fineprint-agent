import type { Citation, Decisions, Run } from '@/lib/types'
import ClaimReview from './ClaimReview'
import Progress from './Progress'
import Results from './Results'

type Props = {
  run: Run | null
  isStarted: boolean
  hasDocuments: boolean
  citation: Citation | null
  onStart: () => void
  onDecide: (decisions: Decisions) => void
  onOpen: (citation: Citation) => void
}

/** The middle panel. What it shows depends on where the run is. */
export default function DiscussionPanel(props: Props) {
  return (
    <section className="panel" aria-label="Review">
      <Content {...props} />
    </section>
  )
}

function Content({ run, isStarted, hasDocuments, citation, onStart, onDecide, onOpen }: Props) {
  if (!isStarted) {
    return (
      <div className="welcome">
        <h2>Check what a borrower says against what the documents show</h2>
        <p>
          The agent reads every file, questions its own claims and shows a quote for each one. You decide what goes in
          the report. It does not decide whether to lend.
        </p>
        <button className="main" disabled={!hasDocuments} onClick={onStart}>
          Check this application
        </button>
        {!hasDocuments && <p className="hint">Add files on the left first, or use the example company.</p>}
      </div>
    )
  }

  switch (run?.status) {
    case 'waiting_for_review':
      return <ClaimReview claims={run.claims} citation={citation} onDecide={onDecide} onOpen={onOpen} />
    case 'done':
      return <Results run={run} citation={citation} onOpen={onOpen} />
    case 'failed':
      return (
        <div className="welcome">
          <h2>The review stopped</h2>
          <p>{run.error ?? 'The agent did not say why.'}</p>
          <p className="hint">Choose “Start over” at the top to try again.</p>
        </div>
      )
    default:
      return <Progress activity={run?.activity ?? []} isWriting={run?.status === 'writing'} />
  }
}
