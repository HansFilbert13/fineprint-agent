import { useRef, useState } from 'react'

type Props = {
  name: string
  onRename: (name: string) => Promise<void>
}

/** The name in the top bar. Click it to change it: Enter saves, Escape leaves it as it was. */
export default function ResearchName({ name, onRename }: Props) {
  const [draft, setDraft] = useState<string | null>(null) // null: not being changed
  const [saving, setSaving] = useState('')
  const isCancelled = useRef(false)

  async function finish() {
    const wanted = draft?.trim() ?? ''
    setDraft(null)
    if (isCancelled.current || !wanted || wanted === name) return
    setSaving(wanted) // show the new name at once
    await onRename(wanted)
    setSaving('')
  }

  if (draft === null) {
    return (
      <h1 className="research-name">
        <button
          title="Click to rename"
          aria-label={`${saving || name}. Rename`}
          onClick={() => {
            isCancelled.current = false
            setDraft(saving || name)
          }}
        >
          {saving || name}
        </button>
      </h1>
    )
  }
  return (
    <div className="research-name">
      <input
        autoFocus
        aria-label="Name of this research"
        value={draft}
        maxLength={100}
        autoComplete="off"
        onFocus={(event) => event.target.select()}
        onChange={(event) => setDraft(event.target.value)}
        onBlur={finish}
        onKeyDown={(event) => {
          if (event.nativeEvent.isComposing) return // Enter also ends a Chinese word
          if (event.key === 'Escape') isCancelled.current = true
          if (event.key === 'Enter' || event.key === 'Escape') event.currentTarget.blur()
        }}
      />
    </div>
  )
}
