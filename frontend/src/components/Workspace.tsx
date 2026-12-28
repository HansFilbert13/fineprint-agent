'use client'

import Link from 'next/link'
import { useEffect, useState, type CSSProperties } from 'react'
import { api, isGone, message } from '@/lib/api'
import { smoothly } from '@/lib/motion'
import { savedSizes, saveSizes, type Sizes, type View } from '@/lib/panels'
import { Titles } from '@/lib/titles'
import DiscussionPanel from './DiscussionPanel'
import PanelDividers from './PanelDividers'
import ResearchName from './ResearchName'
import SourcePanel from './SourcePanel'
import StudioPanel from './StudioPanel'
import TopBar from './TopBar'
import Working from './Working'
import type { Citation, Decisions, OutputFile, Research, Settings } from '@/lib/types'

const NONE = {}

/** The page of one research. Holds what the three panels share: the research and what is open. */
export default function Workspace({ id }: { id: string }) {
  const [settings, setSettings] = useState<Settings | null>(null)
  const [research, setResearch] = useState<Research | null>(null)
  const [isMissing, setIsMissing] = useState(false)
  const [citation, setCitation] = useState<Citation | null>(null)
  const [output, setOutput] = useState<OutputFile | null>(null)
  const [isFinding, setIsFinding] = useState(false) // the search results fill a wide left panel
  const [asked, setAsked] = useState(0) // how often the middle panel led to Sources
  const [allSizes, setAllSizes] = useState(savedSizes) // the widths that the user dragged
  const [error, setError] = useState('')

  const isWorking = research?.status === 'running' || research?.status === 'writing'
  const mustAsk = !research || isWorking
  const view: View = isFinding && !isWorking ? 'searching' : output ? 'viewing' : citation ? 'reading' : 'overview'
  const sizes = allSizes[view] ?? null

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

  /** False if the search did not work. */
  async function search(company: string) {
    let hasWorked = false
    await attempt(async () => {
      const found = await api.searchReports(id, company)
      hasWorked = true
      return found
    })
    return hasWorked
  }

  /** One after another, so one that fails does not stop the rest. Returns why, by address. */
  async function addReports(urls: string[]) {
    const failed: Record<string, string> = {}
    for (const url of urls) {
      try {
        setResearch(await api.addReport(id, url))
      } catch (problem) {
        failed[url] = message(problem)
      }
    }
    return failed
  }

  // Only one side is open at a time, or the middle would get too narrow to read.
  function openSource(source: Citation | null) {
    smoothly(() => {
      setCitation(source)
      setIsFinding(false)
      if (source) setOutput(null)
    })
  }

  function widenSources(isWide: boolean) {
    smoothly(() => {
      setIsFinding(isWide)
      if (isWide) setOutput(null)
    })
  }

  function leadToSources() {
    smoothly(() => {
      setCitation(null)
      setAsked((times) => times + 1)
    })
  }

  function openOutput(file: OutputFile | null) {
    smoothly(() => {
      setOutput(file)
      setIsFinding(false)
      if (file) setCitation(null)
    })
  }

  /** An edited file has a new name and address, so find the open one again. */
  function latest(open: OutputFile | null): OutputFile | null {
    const isPdf = (file: OutputFile) => file.file_name.endsWith('.pdf')
    return (open && research?.files.find((file) => file.kind === open.kind && isPdf(file) === isPdf(open))) ?? null
  }

  const placeOf = (file: OutputFile) => research?.files.findIndex((other) => other.url === file.url) ?? -1

  /** The editor shows its own problems, because it covers the page. */
  async function saveEdit(file: OutputFile, content: Blob) {
    setResearch(await api.saveEdit(id, placeOf(file), file.file_name, content))
  }

  function resize(changed: Sizes | null) {
    const next = { ...allSizes, [view]: changed ?? undefined }
    setAllSizes(next)
    saveSizes(next)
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
    <Titles value={research?.titles ?? NONE}>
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
          <main
            className={`workspace ${view} ${sizes ? 'sized' : ''}`}
            style={sizes ? ({ '--left': `${sizes.left}%`, '--right': `${sizes.right}%` } as CSSProperties) : undefined}
          >
            <SourcePanel
              research={research}
              citation={citation}
              settings={settings}
              isFinding={isFinding}
              asked={asked}
              onUpload={(files) => attempt(() => api.uploadDocuments(id, files))}
              onSearch={search}
              onAddReports={addReports}
              onFinding={widenSources}
              onRemove={(docId) => attempt(() => api.removeDocument(id, docId))}
              onExample={() => attempt(() => api.useExample(id))}
              onOpen={openSource}
            />
            <DiscussionPanel
              research={research}
              settings={settings}
              citation={citation}
              onStart={(maySendNames, withoutReport = false) => attempt(() => api.start(id, maySendNames, withoutReport))}
              onAddSources={leadToSources}
              onDecide={(decisions: Decisions) => attempt(() => api.sendDecisions(id, decisions))}
              onOpen={openSource}
              onResearch={setResearch}
            />
            <StudioPanel
              research={research}
              output={latest(output)}
              onView={openOutput}
              onMake={(kind) => attempt(() => api.makeFile(id, kind))}
              onDesign={(design) => attempt(() => api.chooseDesign(id, design))}
              onSaveEdit={saveEdit}
              onUndoEdit={(file) => attempt(() => api.undoEdit(id, placeOf(file), file.file_name))}
            />
            <PanelDividers sizes={sizes} onSizes={resize} />
          </main>
        )}
      </div>
    </Titles>
  )
}
