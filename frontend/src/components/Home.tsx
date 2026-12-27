'use client'

import { useEffect, useState, type FormEvent } from 'react'
import { api, message } from '@/lib/api'
import type { Settings, Summary } from '@/lib/types'
import NewResearch from './NewResearch'
import ResearchCard from './ResearchCard'
import TopBar from './TopBar'
import Window from './Window'
import Working from './Working'

type Open = { window: 'new' } | { window: 'rename' | 'delete'; research: Summary }

/** The first page: every research as a card. */
export default function Home() {
  const [settings, setSettings] = useState<Settings | null>(null)
  const [researches, setResearches] = useState<Summary[] | null>(null) // null while loading
  const [search, setSearch] = useState('')
  const [sort, setSort] = useState<'recent' | 'title'>('recent')
  const [open, setOpen] = useState<Open | null>(null)
  const [error, setError] = useState('')

  async function refresh() {
    setResearches(await api.listResearches())
  }

  // Ask again now and then, so a card shows when the agent is done.
  useEffect(() => {
    let stopped = false
    let timer = 0
    async function check() {
      try {
        const [latest, list] = await Promise.all([api.getSettings(), api.listResearches()])
        if (stopped) return
        setSettings(latest)
        setResearches(list)
        setError('')
      } catch (problem) {
        if (!stopped) setError(message(problem))
      }
      if (!stopped) timer = window.setTimeout(check, 4000)
    }
    check()
    return () => {
      stopped = true
      window.clearTimeout(timer)
    }
  }, [])

  const words = search.trim().toLowerCase()
  const shown = (researches ?? []).filter((research) => research.name.toLowerCase().includes(words))
  if (sort === 'title') shown.sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true }))

  return (
    <div className="app">
      <TopBar settings={settings} />
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      <main className="home">
        <div className="home-top">
          <h1>My researches</h1>
          {researches && researches.length > 0 && (
            <>
              <input
                type="search"
                className="field"
                aria-label="Search researches"
                placeholder="Search"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
              />
              <select
                className="field"
                aria-label="Sort researches"
                value={sort}
                onChange={(event) => setSort(event.target.value as typeof sort)}
              >
                <option value="recent">Most recent</option>
                <option value="title">Title</option>
              </select>
            </>
          )}
          <button className="main" onClick={() => setOpen({ window: 'new' })}>
            New research
          </button>
        </div>

        {!researches && !error && <Working>Opening your researches…</Working>}
        {researches?.length === 0 && (
          <p className="nothing">Nothing here yet. Create a research to check a loan application.</p>
        )}
        {researches && researches.length > 0 && shown.length === 0 && (
          <p className="nothing">No research has “{search.trim()}” in its name.</p>
        )}
        <ul className="cards">
          {shown.map((research) => (
            <ResearchCard
              key={research.id}
              research={research}
              onRename={() => setOpen({ window: 'rename', research })}
              onDelete={() => setOpen({ window: 'delete', research })}
            />
          ))}
        </ul>
      </main>

      {open?.window === 'new' && <NewResearch onClose={() => setOpen(null)} />}
      {open?.window === 'rename' && (
        <Rename research={open.research} onDone={refresh} onClose={() => setOpen(null)} />
      )}
      {open?.window === 'delete' && (
        <Delete research={open.research} onDone={refresh} onClose={() => setOpen(null)} />
      )}
    </div>
  )
}

type ChangeProps = {
  research: Summary
  onDone: () => Promise<void>
  onClose: () => void
}

/** Runs a change, closes the window, or says why it did not work. */
function useChange({ onDone, onClose }: ChangeProps) {
  const [problem, setProblem] = useState('')
  const [isBusy, setIsBusy] = useState(false)

  async function run(change: () => Promise<unknown>) {
    setIsBusy(true)
    try {
      await change()
      await onDone()
      onClose()
    } catch (error) {
      setProblem(message(error))
      setIsBusy(false)
    }
  }
  return { problem, isBusy, run }
}

function Rename(props: ChangeProps) {
  const [name, setName] = useState(props.research.name)
  const { problem, isBusy, run } = useChange(props)

  function submit(event: FormEvent) {
    event.preventDefault()
    run(() => api.renameResearch(props.research.id, name))
  }

  return (
    <Window title="Rename research" onClose={props.onClose}>
      <form onSubmit={submit}>
        <input
          className="field"
          aria-label="Name"
          value={name}
          maxLength={100}
          autoComplete="off"
          onChange={(event) => setName(event.target.value)}
          onFocus={(event) => event.target.select()}
        />
        <p className="problem" aria-live="polite">
          {problem}
        </p>
        <div className="actions end">
          <button type="button" className="quiet" onClick={props.onClose}>
            Cancel
          </button>
          <button className="main" disabled={isBusy || !name.trim()}>
            Rename
          </button>
        </div>
      </form>
    </Window>
  )
}

function Delete(props: ChangeProps) {
  const { problem, isBusy, run } = useChange(props)
  return (
    <Window title={`Delete “${props.research.name}”?`} onClose={props.onClose}>
      <p>Its uploaded files, findings, memo, slides and log are removed from this computer. This cannot be undone.</p>
      <p className="problem" aria-live="polite">
        {problem}
      </p>
      <div className="actions end">
        <button className="quiet" onClick={props.onClose}>
          Cancel
        </button>
        <button
          className="remove"
          disabled={isBusy}
          onClick={() => run(() => api.deleteResearch(props.research.id))}
        >
          Delete
        </button>
      </div>
    </Window>
  )
}
