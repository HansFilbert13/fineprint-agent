import { useContext } from 'react'
import { Titles } from '@/lib/titles'
import type { Research, Settings } from '@/lib/types'
import { count } from '@/lib/words'
import StartBox from './StartBox'

type Props = {
  research: Research
  settings: Settings | null
  onStart: (maySendNames: boolean) => Promise<void>
}

/** Above a result that does not know the newest files yet. */
export default function CheckAgain({ research, settings, onStart }: Props) {
  const titles = useContext(Titles)
  const { new_files: files, rerun_error: problem, status } = research
  return (
    <section className="again" aria-label="New files">
      {problem && (
        <p className="unproven" role="alert">
          Checking again did not work: {problem} The result below is still the older one.
        </p>
      )}
      <h2>{count(files.length, 'new file')} not checked yet</h2>
      <p>{files.map((file) => titles[file] ?? file).join(', ')}</p>
      <p className="hint">
        Checking again reads every file from the start and replaces {status === 'done' ? 'this report' : 'your answers so far'}.
      </p>
      {research.files.some((file) => file.is_edited) && (
        <p className="hint">Your edits to the memo or slides are not carried over. Download them first if you need them.</p>
      )}
      <StartBox research={research} settings={settings} onStart={onStart}>
        Check again with the new files
      </StartBox>
    </section>
  )
}
