import type { Citation, Decisions, Research, Settings } from '@/lib/types'
import ActivityLog from './ActivityLog'
import CheckAgain from './CheckAgain'
import ClaimReview from './ClaimReview'
import Progress from './Progress'
import ReportNeeded from './ReportNeeded'
import ResultTabs from './ResultTabs'
import Welcome from './Welcome'

type Props = {
  research: Research
  settings: Settings | null
  citation: Citation | null
  onStart: (maySendNames: boolean, withoutReport?: boolean) => Promise<void>
  onUpload: (files: File[]) => Promise<void>
  onSearch: (company: string) => Promise<void>
  onAddReport: (url: string) => Promise<void>
  onDecide: (decisions: Decisions) => Promise<void>
  onOpen: (citation: Citation) => void
}

/** The middle panel. What it shows depends on where the research is. */
export default function DiscussionPanel(props: Props) {
  const { research, settings, onStart } = props
  const { id, status, activity } = research
  const isWorking = status === 'running' || status === 'writing'
  // The key closes the log when the agent stops, so it does not push the claims down.
  const log = activity.length > 0 && (
    <ActivityLog key={isWorking ? 'working' : 'stopped'} researchId={id} steps={activity} />
  )
  return (
    <section className={status === 'done' ? 'panel has-tabs' : 'panel'} aria-label="Review">
      {!isWorking && log}
      {research.new_files.length > 0 && (
        <CheckAgain research={research} settings={settings} onStart={onStart} />
      )}
      <Content {...props} />
      {isWorking && log}
    </section>
  )
}

function Content({ research, settings, citation, onStart, onDecide, onOpen, onUpload, onSearch, onAddReport }: Props) {
  switch (research.status) {
    case 'running':
    case 'writing':
      return <Progress latest={research.activity.at(-1)} isWriting={research.status === 'writing'} />
    case 'waiting_for_accounts':
      return (
        <ReportNeeded
          research={research}
          settings={settings}
          onUpload={onUpload}
          onSearch={onSearch}
          onAdd={onAddReport}
          onSkip={() => onStart(false, true)}
        />
      )
    case 'waiting_for_review':
      return <ClaimReview research={research} citation={citation} onDecide={onDecide} onOpen={onOpen} />
    case 'done':
      return <ResultTabs research={research} citation={citation} onOpen={onOpen} />
    default: // not started, or stopped by a problem
      return <Welcome research={research} settings={settings} onStart={onStart} />
  }
}
