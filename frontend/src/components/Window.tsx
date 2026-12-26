import { useEffect, useRef, type ReactNode } from 'react'

type Props = {
  title: string
  onClose: () => void
  children: ReactNode
}

/** A window over the page. Escape and a click beside it close it. */
export default function Window({ title, onClose, children }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const box = dialog.current
    box?.showModal() // the browser keeps the keyboard inside it
    return () => box?.close()
  }, [])

  return (
    <dialog
      ref={dialog}
      className="window"
      aria-labelledby="window-title"
      onCancel={(event) => {
        event.preventDefault() // React removes it, not the browser
        onClose()
      }}
      onMouseDown={(event) => event.target === dialog.current && onClose()}
    >
      <div className="window-inside">
        <h2 id="window-title">{title}</h2>
        {children}
      </div>
    </dialog>
  )
}
