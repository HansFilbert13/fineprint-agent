'use client'

import { useEffect, useState } from 'react'
import { api } from '@/lib/api'
import DiscussionPanel from './DiscussionPanel'
import SourcePanel from './SourcePanel'
import StudioPanel from './StudioPanel'
import type { Citation, Decisions, DocumentInfo, Run } from '@/lib/types'

/** Holds what the three panels share: the files, the run and the open quote. */
export default function Workspace() {
  const [documents, setDocuments] = useState<DocumentInfo[]>([])
  const [runId, setRunId] = useState<string | null>(null)
  const [run, setRun] = useState<Run | null>(null)
  const [citation, setCitation] = useState<Citation | null>(null)
  const [error, setError] = useState('')

  const isWorking = runId !== null && (run === null || run.status === 'running' || run.status === 'writing')

  // Ask for news every second while the agent works. Stop when a person must act.
  useEffect(() => {
    if (!runId || !isWorking) return
    let stopped = false
    let timer = 0
    async function check(id: string) {
      try {
        const latest = await api.getRun(id)
        if (stopped) return
        setRun(latest)
        setError('')
      } catch (problem) {
        if (!stopped) setError(`Could not reach the agent, trying again. ${message(problem)}`)
      }
      if (!stopped) timer = window.setTimeout(() => check(id), 1000)
    }
    check(runId)
    return () => {
      stopped = true
      window.clearTimeout(timer)
    }
  }, [runId, isWorking])

  /** Run something that can fail, and show why if it does. */
  async function attempt(action: () => Promise<void>) {
    setError('')
    try {
      await action()
    } catch (problem) {
      setError(message(problem))
    }
  }

  const start = () => attempt(async () => setRunId(await api.startRun()))

  const decide = (decisions: Decisions) =>
    attempt(async () => {
      if (!runId || !run) return
      await api.sendDecisions(runId, decisions)
      setRun({ ...run, status: 'writing' })
    })

  function startOver() {
    setDocuments([])
    setRunId(null)
    setRun(null)
    setCitation(null)
    setError('')
  }

  return (
    <div className="app">
      <header className="top">
        <h1>Fine Print</h1>
        {api.isSample && <p className="sample">Sample: replays one saved run of a made-up company</p>}
        {documents.length > 0 && (
          <button className="quiet" onClick={startOver}>
            Start over
          </button>
        )}
      </header>

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      <main className={citation ? 'workspace reading' : 'workspace'}>
        <SourcePanel
          documents={documents}
          notChecked={run?.not_checked ?? {}}
          citation={citation}
          isLocked={runId !== null}
          onUpload={(files) => attempt(async () => setDocuments(await api.uploadDocuments(files)))}
          onExample={() => attempt(async () => setDocuments(await api.loadExample()))}
          onOpen={setCitation}
        />
        <DiscussionPanel
          run={run}
          isStarted={runId !== null}
          hasDocuments={documents.length > 0}
          citation={citation}
          onStart={start}
          onDecide={decide}
          onOpen={setCitation}
        />
        <StudioPanel run={run} />
      </main>
    </div>
  )
}

function message(problem: unknown): string {
  return problem instanceof Error ? problem.message : 'Something went wrong.'
}
