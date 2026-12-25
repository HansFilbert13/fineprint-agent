import type { Case, Citation, Decisions, Run, Settings } from '@/lib/types'
import ActivityLog from './ActivityLog'
import ClaimReview from './ClaimReview'
import Progress from './Progress'
import Results from './Results'
import Welcome from './Welcome'

type Props = {
  run: Run | null
  borrower: Case | null
  settings: Settings | null
  citation: Citation | null
  onStart: (isMadeUp: boolean) => Promise<void>
  onDecide: (decisions: Decisions) => void
  onOpen: (citation: Citation) => void
}

/** The middle panel. What it shows depends on where the run is. */
export default function DiscussionPanel(props: Props) {
  const { run } = props
  const isWorking = run?.status === 'running' || run?.status === 'writing'
  // The key closes the log when the agent stops, so it does not push the claims down.
  const log = run && run.activity.length > 0 && (
    <ActivityLog key={isWorking ? 'working' : 'stopped'} runId={run.run_id} steps={run.activity} />
  )
  return (
    <section className="panel" aria-label="Review">
      {!isWorking && log}
      <Content {...props} />
      {isWorking && log}
    </section>
  )
}

function Content({ run, borrower, settings, citation, onStart, onDecide, onOpen }: Props) {
  if (!run) return <Welcome borrower={borrower} settings={settings} onStart={onStart} />

  switch (run.status) {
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
      return <Progress latest={run.activity.at(-1)} isWriting={run.status === 'writing'} />
  }
}
