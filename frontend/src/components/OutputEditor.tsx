import dynamic from 'next/dynamic'
import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { message } from '@/lib/api'
import type { OutputFile } from '@/lib/types'
import FileIcon from './FileIcon'
import Working from './Working'

type GetContent = () => Promise<Uint8Array | ArrayBuffer | null> // the file as it is now. null: the editor cannot save it

export type EditorProps = {
  name: string
  content: Uint8Array
  onReady: (getContent: GetContent) => void
  onChange: () => void
  onSave: () => void // from the menu of the editor
  onOther: () => void // the user wants to open another file
}

// Both are large, so they are loaded only when somebody edits. They need a browser, so Next.js must not run them on the server.
const MemoEditor = dynamic(() => import('./MemoEditor'), {
  ssr: false,
  loading: () => <Working isLarge>Opening the editor…</Working>,
})
const SlidesEditor = dynamic(() => import('./SlidesEditor'), {
  ssr: false,
  loading: () => <Working isLarge>Opening the editor…</Working>,
})

type Props = {
  file: OutputFile // the newest version
  onSave: (content: Blob) => Promise<void> // throws if it is not saved
  onClose: () => void
}

/** The memo or the slides over the whole window, to change by hand. */
export default function OutputEditor({ file, onSave, onClose }: Props) {
  const [content, setContent] = useState<Uint8Array | null>(null)
  const [problem, setProblem] = useState('')
  const [state, setState] = useState<'same' | 'changed' | 'saving' | 'saved'>('same')
  const [isLeaving, setIsLeaving] = useState(false) // asks what to do with changes that are not saved
  const getContent = useRef<GetContent | null>(null)
  const changes = useRef(0) // so a change that is made during saving still counts as not saved
  const [url] = useState(file.url) // saving gives the file a new address, but must not open it again
  const hasChanges = state === 'changed' || state === 'saving'

  useEffect(() => {
    let closed = false
    async function open() {
      const response = await fetch(url)
      if (!response.ok) throw new Error('This file could not be opened.')
      const bytes = new Uint8Array(await response.arrayBuffer())
      if (!closed) setContent(bytes)
    }
    open().catch((error) => !closed && setProblem(message(error)))
    return () => {
      closed = true
    }
  }, [url])

  // Nothing behind the editor can be used while it is open.
  useEffect(() => {
    const page = document.querySelector<HTMLElement>('.app')
    if (page) page.inert = true
    return () => {
      if (page) page.inert = false
    }
  }, [])

  // The browser asks before the page is closed.
  useEffect(() => {
    if (!hasChanges) return
    const ask = (event: BeforeUnloadEvent) => event.preventDefault()
    window.addEventListener('beforeunload', ask)
    return () => window.removeEventListener('beforeunload', ask)
  }, [hasChanges])

  async function read(): Promise<Blob> {
    const bytes = await getContent.current?.()
    if (!bytes) throw new Error('The editor could not make the file. Undo your last change and try again.')
    return new Blob([bytes as BlobPart])
  }

  async function save(): Promise<boolean> {
    if (state === 'saving') return false
    const before = changes.current
    setProblem('')
    setState('saving')
    try {
      await onSave(await read())
      setState(changes.current === before ? 'saved' : 'changed')
      return true
    } catch (error) {
      setProblem(message(error))
      setState('changed')
      return false
    }
  }

  /** If it cannot be saved here, the work is not lost. */
  async function download() {
    try {
      const link = document.createElement('a')
      link.href = URL.createObjectURL(await read())
      link.download = file.file_name
      link.click()
      window.setTimeout(() => URL.revokeObjectURL(link.href), 60_000)
    } catch (error) {
      setProblem(message(error))
    }
  }

  function note() {
    changes.current += 1
    setState((now) => (now === 'saving' ? now : 'changed'))
  }

  const Editor = file.kind === 'memo' ? MemoEditor : SlidesEditor
  return createPortal(
    <section
      className="editor-window"
      aria-label={`Edit ${file.name}`}
      onKeyDownCapture={(event) => {
        if (!(event.metaKey || event.ctrlKey) || event.key.toLowerCase() !== 's') return
        event.preventDefault() // not the browser's own Save
        event.stopPropagation()
        if (hasChanges) save()
      }}
    >
      <header className="editor-top">
        <FileIcon name={file.file_name} />
        <h2>{file.name}</h2>
        <p className="hint" role="status">
          {{ same: 'Changes you make are kept as your own version.', changed: 'Not saved yet', saving: 'Saving…', saved: 'Saved' }[state]}
        </p>
        <button className="main" disabled={state !== 'changed'} onClick={save}>
          Save
        </button>
        <button className="quiet" disabled={state === 'saving'} onClick={() => (hasChanges ? setIsLeaving(true) : onClose())}>
          Close
        </button>
      </header>

      {isLeaving && (
        <div className="editor-note" role="alertdialog" aria-label="Changes that are not saved">
          <p>Your last changes are not saved.</p>
          <button className="main" autoFocus onClick={async () => ((await save()) ? onClose() : setIsLeaving(false))}>
            Save and close
          </button>
          <button className="quiet" onClick={onClose}>
            Close without saving
          </button>
          <button className="quiet" onClick={() => setIsLeaving(false)}>
            Keep editing
          </button>
        </div>
      )}
      {problem && (
        <div className="editor-note" role="alert">
          <p>{problem}</p>
          {hasChanges && (
            <button className="quiet" onClick={download}>
              Download my version
            </button>
          )}
        </div>
      )}

      <div className="editor-room">
        {content ? (
          <Editor
            name={file.name}
            content={content}
            onReady={(get) => {
              getContent.current = get
            }}
            onChange={note}
            onSave={save}
            onOther={() => setProblem('Only this file can be edited here. Close the editor to open another one.')}
          />
        ) : (
          !problem && <Working isLarge>Opening the file…</Working>
        )}
      </div>
    </section>,
    document.body,
  )
}
