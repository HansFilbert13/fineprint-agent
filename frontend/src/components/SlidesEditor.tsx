import '@pptx-editor.dev/react/styles.css'
import { PptxEditor } from '@pptx-editor.dev/react'
import { useRef } from 'react'
import type { EditorProps } from './OutputEditor'

/** PowerPoint files. The editor runs in this browser and sends nothing away. */
export default function SlidesEditor({ content, onReady, onChange }: EditorProps) {
  const revision = useRef<number | null>(null)
  return (
    <PptxEditor
      document={content}
      onReady={(editor) => onReady(async () => editor.save())}
      onChange={(editor) => {
        // It also tells about a click or another slide. Only a new revision changes the file.
        const { status, revision: now } = editor.snapshot()
        if (status !== 'ready') return
        if (revision.current !== null && now !== revision.current) onChange()
        revision.current = now
      }}
    />
  )
}
