import type { KeyboardEvent } from 'react'
import { useRef, useState } from 'react'
import type { Citation, Research, Settings } from '@/lib/types'
import QuestionBox from './QuestionBox'
import Results from './Results'

type Props = {
  research: Research
  settings: Settings | null
  citation: Citation | null
  onOpen: (citation: Citation) => void
  onResearch: (research: Research) => void
}

type Tab = 'claims' | 'chat'

/** A finished review: its claims or the chat, each with the whole panel. Both stay loaded, so nothing is lost by switching. */
export default function ResultTabs({ research, settings, citation, onOpen, onResearch }: Props) {
  const [tab, setTab] = useState<Tab>('claims')
  const buttons = useRef<Partial<Record<Tab, HTMLButtonElement | null>>>({})
  const tabs: { id: Tab; name: string }[] = [
    { id: 'claims', name: 'Claims checked' },
    { id: 'chat', name: 'Chat agent' },
  ]

  function move(event: KeyboardEvent) {
    if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return
    const other = tab === 'claims' ? 'chat' : 'claims'
    setTab(other)
    buttons.current[other]?.focus()
  }

  return (
    <>
      <div className="tabs" role="tablist" aria-label="What to show" onKeyDown={move}>
        {tabs.map(({ id, name }) => (
          <button
            key={id}
            id={`tab-${id}`}
            ref={(button) => {
              buttons.current[id] = button
            }}
            role="tab"
            aria-selected={tab === id}
            aria-controls={`show-${id}`}
            tabIndex={tab === id ? 0 : -1}
            onClick={() => setTab(id)}
          >
            {name}
          </button>
        ))}
      </div>
      <div id="show-claims" className="tab-content" role="tabpanel" aria-labelledby="tab-claims" hidden={tab !== 'claims'}>
        <Results research={research} citation={citation} onOpen={onOpen} />
      </div>
      <div id="show-chat" className="tab-content" role="tabpanel" aria-labelledby="tab-chat" hidden={tab !== 'chat'}>
        <QuestionBox research={research} settings={settings} citation={citation} onOpen={onOpen} onResearch={onResearch} />
      </div>
    </>
  )
}
