'use client'

import Image from 'next/image'
import { useEffect, useState } from 'react'
import { api, isGone } from '@/lib/api'
import { remember, remembered } from '@/lib/remember'
import DiscussionPanel from './DiscussionPanel'
import SourcePanel from './SourcePanel'
import StudioPanel from './StudioPanel'
import type { Case, Citation, Decisions, Run, Settings } from '@/lib/types'

/** Holds what the three panels share: the files, the run and the open quote. */
export default function Workspace() {
  const [settings, setSettings] = useState<Settings | null>(null)
  const [borrower, setBorrower] = useState<Case | null>(null)
  const [run, setRun] = useState<Run | null>(null)
  const [citation, setCitation] = useState<Citation | null>(null)
  const [error, setError] = useState('')

  const runId = run?.run_id
  const isWorking = run?.status === 'running' || run?.status === 'writing'

  // When the page opens: which model is used, and was a review open before a refresh?
  useEffect(() => {
    api.getSettings().then(setSettings, (problem) => setError(message(problem)))
    const open = remembered()
    if (!open) return
    api.getRun(open.runId).then(
      (latest) => {
        setBorrower(open.borrower)
        setRun(latest)
      },
      (problem) => {
        if (isGone(problem)) remember(null)
      },
    )
  }, [])

  useEffect(() => {
    if (borrower && runId) remember({ borrower, runId })
  }, [borrower, runId])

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
        if (stopped) return
        if (isGone(problem)) {
          setRun((last) => last && { ...last, status: 'failed', error: message(problem) })
          return
        }
        setError(`${message(problem)} Trying again.`)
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

  const start = (isMadeUp: boolean) =>
    attempt(async () => {
      if (borrower) setRun(await api.startRun(borrower.case_id, isMadeUp))
    })

  const decide = (decisions: Decisions) =>
    attempt(async () => {
      if (runId) setRun(await api.sendDecisions(runId, decisions))
    })

  function startOver() {
    remember(null)
    setBorrower(null)
    setRun(null)
    setCitation(null)
    setError('')
  }

  return (
    <div className="app">
      <header className="top">
        <h1>
          <Image src="/icon.svg" alt="" width="28" height="28" />
          Fine Print
        </h1>
        {settings?.practice && <p className="sample">Practice: prepared answers for a made-up company, no model</p>}
        {settings && !settings.practice && <p className="hint">Model: {settings.model}</p>}
        {borrower && !isWorking && (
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
          borrower={borrower}
          notChecked={{ ...borrower?.ignored, ...run?.not_checked }}
          citation={citation}
          isLocked={run !== null}
          onUpload={(files) =>
            attempt(async () => setBorrower(await api.uploadDocuments(files, borrower?.case_id)))
          }
          onExample={() => attempt(async () => setBorrower(await api.openExample()))}
          onOpen={setCitation}
        />
        <DiscussionPanel
          run={run}
          borrower={borrower}
          settings={settings}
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
