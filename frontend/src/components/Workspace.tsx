'use client'

import Link from 'next/link'
import { useEffect, useState } from 'react'
import { api, isGone, message } from '@/lib/api'
import { smoothly } from '@/lib/motion'
import DiscussionPanel from './DiscussionPanel'
import ResearchName from './ResearchName'
import SourcePanel from './SourcePanel'
import StudioPanel from './StudioPanel'
import TopBar from './TopBar'
import Working from './Working'
import type { Citation, Decisions, OutputFile, Research, Settings } from '@/lib/types'

/** The page of one research. Holds what the three panels share: the research and what is open. */
export default function Workspace({ id }: { id: string }) {
  const [settings, setSettings] = useState<Settings | null>(null)
  const [research, setResearch] = useState<Research | null>(null)
  const [isMissing, setIsMissing] = useState(false)
  const [citation, setCitation] = useState<Citation | null>(null)
  const [output, setOutput] = useState<OutputFile | null>(null)
  const [error, setError] = useState('')

  const isWorking = research?.status === 'running' || research?.status === 'writing'
  const mustAsk = !research || isWorking

  useEffect(() => {
    api.getSettings().then(setSettings, (problem) => setError(message(problem)))
  }, [])

  // Open the research, then ask for news every second while the agent works. Stop when a person must act.
  useEffect(() => {
    if (!mustAsk) return
    let stopped = false
    let timer = 0
    async function check() {
      try {
        const latest = await api.getResearch(id)
        if (stopped) return
        setResearch(latest)
        setError('')
      } catch (problem) {
        if (stopped) return
        if (isGone(problem)) return setIsMissing(true)
        setError(`${message(problem)} Trying again.`)
      }
      if (!stopped) timer = window.setTimeout(check, 1000)
    }
    check()
    return () => {
      stopped = true
      window.clearTimeout(timer)
    }
  }, [id, mustAsk])

  /** Do something that changes the research, and show why if it fails. */
  async function attempt(action: () => Promise<Research>) {
    setError('')
    try {
      setResearch(await action())
    } catch (problem) {
      setError(message(problem))
    }
  }

  // The left panel and the middle one can both add files.
  const upload = (files: File[]) => attempt(() => api.uploadDocuments(id, files))
  const search = (company: string) => attempt(() => api.searchReports(id, company))
  const addReport = (url: string) => attempt(() => api.addReport(id, url))

  // Only one side is open at a time, or the middle would get too narrow to read.
  function openSource(source: Citation | null) {
    smoothly(() => {
      setCitation(source)
      if (source) setOutput(null)
    })
  }

  function openOutput(file: OutputFile | null) {
    smoothly(() => {
      setOutput(file)
      if (file) setCitation(null)
    })
  }

  if (isMissing) {
    return (
      <div className="app">
        <TopBar settings={settings} />
        <main className="home">
          <h1>This research does not exist any more</h1>
          <p className="nothing">
            It may have been deleted. <Link href="/">See all researches</Link>
          </p>
        </main>
      </div>
    )
  }

  return (
    <div className="app">
      <TopBar settings={settings}>
        {research && (
          <ResearchName name={research.name} onRename={(name) => attempt(() => api.renameResearch(id, name))} />
        )}
      </TopBar>

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      {!research && !error && (
        <main className="home">
          <Working isLarge>Opening the research…</Working>
        </main>
      )}

      {research && (
        <main className={`workspace ${citation ? 'reading' : ''} ${output ? 'viewing' : ''}`}>
          <SourcePanel
            research={research}
            citation={citation}
            settings={settings}
            onUpload={upload}
            onSearch={search}
            onAddReport={addReport}
            onRemove={(docId) => attempt(() => api.removeDocument(id, docId))}
            onExample={() => attempt(() => api.useExample(id))}
            onOpen={openSource}
          />
          <DiscussionPanel
            research={research}
            settings={settings}
            citation={citation}
            onStart={(maySendNames, withoutReport = false) => attempt(() => api.start(id, maySendNames, withoutReport))}
            onUpload={upload}
            onSearch={search}
            onAddReport={addReport}
            onDecide={(decisions: Decisions) => attempt(() => api.sendDecisions(id, decisions))}
            onOpen={openSource}
          />
          <StudioPanel
            research={research}
            output={output}
            onView={openOutput}
            onMake={(kind) => attempt(() => api.makeFile(id, kind))}
            onDesign={(design) => attempt(() => api.chooseDesign(id, design))}
          />
        </main>
      )}
    </div>
  )
}
