import '@docx-editor.dev/core/styles/editor.css'
import { packagedFonts } from '@docx-editor.dev/fonts'
import { DocxEditor, useFonts, type DocxEditorRef } from '@docx-editor.dev/react'
import { useRef } from 'react'
import type { EditorProps } from './OutputEditor'

/** Word files. The editor runs in this browser and sends nothing away. */
export default function MemoEditor({ name, content, onReady, onChange, onSave, onOther }: EditorProps) {
  const fonts = useFonts(packagedFonts())
  const editor = useRef<DocxEditorRef>(null)
  return (
    <DocxEditor
      ref={editor}
      document={content}
      fonts={fonts}
      mode="edit"
      measurementUnit="cm"
      title={name}
      menu={{ reportIssue: false, onOpen: onOther, onSave }}
      onReady={() => onReady(async () => editor.current?.save() ?? null)}
      onChange={(change) => !change.source && onChange()}
    />
  )
}
