import Link from 'next/link'
import { useEffect, useRef, useState } from 'react'
import { agentName } from '@/lib/agents'
import type { ResearchStatus, Summary } from '@/lib/types'
import { count, shortDate } from '@/lib/words'

const STATUS: Record<ResearchStatus, string> = {
  not_started: 'Not started',
  running: 'Working',
  waiting_for_accounts: 'Needs the annual report',
  waiting_for_review: 'Needs your review',
  writing: 'Working',
  done: 'Done',
  failed: 'Stopped',
  stopped: 'Stopped',
}

type Props = {
  research: Summary
  onRename: () => void
  onDelete: () => void
}

export default function ResearchCard({ research, onRename, onDelete }: Props) {
  const { id, name, agent, status, updated_at, file_count, finding_count } = research
  return (
    <li className="card">
      <BankIcon />
      <h2>
        {/* The link covers the whole card, see .card a in globals.css */}
        <Link href={`/research/${id}`}>{name}</Link>
      </h2>
      <p className="hint">
        {agentName(agent)} · {shortDate(updated_at)} · {count(file_count, 'file')}
      </p>
      <p className={`tag ${status}`}>
        {STATUS[status]}
        {status === 'done' && ` · ${count(finding_count, 'finding')}`}
      </p>
      <CardMenu name={name} onRename={onRename} onDelete={onDelete} />
    </li>
  )
}

function CardMenu({ name, onRename, onDelete }: { name: string; onRename: () => void; onDelete: () => void }) {
  const [isOpen, setIsOpen] = useState(false)
  const menu = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!isOpen) return
    const closeOutside = (event: PointerEvent) => {
      if (!menu.current?.contains(event.target as Node)) setIsOpen(false)
    }
    const closeOnEscape = (event: KeyboardEvent) => event.key === 'Escape' && setIsOpen(false)
    document.addEventListener('pointerdown', closeOutside)
    document.addEventListener('keydown', closeOnEscape)
    return () => {
      document.removeEventListener('pointerdown', closeOutside)
      document.removeEventListener('keydown', closeOnEscape)
    }
  }, [isOpen])

  function choose(action: () => void) {
    setIsOpen(false)
    action()
  }

  return (
    <div className="card-menu" ref={menu}>
      <button aria-label={`Options for ${name}`} aria-expanded={isOpen} onClick={() => setIsOpen(!isOpen)}>
        <svg width="16" height="16" fill="currentColor" aria-hidden="true">
          <circle cx="8" cy="2.5" r="1.5" />
          <circle cx="8" cy="8" r="1.5" />
          <circle cx="8" cy="13.5" r="1.5" />
        </svg>
      </button>
      {isOpen && (
        <div className="menu">
          <button onClick={() => choose(onRename)}>Rename</button>
          <button className="danger" onClick={() => choose(onDelete)}>
            Delete
          </button>
        </div>
      )}
    </div>
  )
}

function BankIcon() {
  return (
    <svg className="card-icon" width="28" height="28" viewBox="0 0 24 24" aria-hidden="true">
      <path d="M3 9.5 12 4l9 5.5M4 9.5h16M6 9.5V17M10 9.5V17M14 9.5V17M18 9.5V17M4 17h16M3 20h18" />
    </svg>
  )
}
