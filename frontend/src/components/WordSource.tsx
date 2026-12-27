import { useEffect, useRef, useState } from 'react'
import { drawWordSource } from '@/lib/word'
import Working from './Working'

type Props = {
  url: string
  quote: string // empty if the file was opened from the list
}

/** Shows an uploaded Word file as one long page, with the quote marked. */
export default function WordSource({ url, quote }: Props) {
  const frame = useRef<HTMLDivElement>(null)
  const [state, setState] = useState<'opening' | 'open' | 'not found' | 'failed'>('opening')

  useEffect(() => {
    // A new box each time, so a file that finishes late cannot draw over another one.
    const box = document.createElement('div')
    box.className = 'word-pages'
    frame.current?.replaceChildren(box)
    let closed = false

    async function open() {
      const response = await fetch(url)
      if (!response.ok) throw new Error('The file is gone.')
      const mark = await drawWordSource(await response.arrayBuffer(), box, quote)
      if (closed) return
      fit()
      setState(quote && !mark ? 'not found' : 'open')
      mark?.scrollIntoView({ block: 'nearest' })
    }

    /** A Word page has a fixed width, so make it as wide as the panel. */
    function fit() {
      box.style.zoom = '1'
      const available = frame.current?.clientWidth
      if (available && box.scrollWidth) box.style.zoom = String(available / box.scrollWidth)
    }

    const watcher = new ResizeObserver(fit)
    if (frame.current) watcher.observe(frame.current)
    open().catch(() => !closed && setState('failed'))
    return () => {
      closed = true
      watcher.disconnect()
      box.remove()
    }
  }, [url, quote])

  return (
    <>
      {state === 'opening' && <Working>Opening the document…</Working>}
      {state === 'failed' && <p className="hint">This file could not be shown. Download it instead.</p>}
      {state === 'not found' && (
        <p className="hint">We could not mark the quote in this file. Look for the words above.</p>
      )}
      <p className="hint">Fonts and page breaks can differ from Word.</p>
      <div className="paper word" ref={frame} />
    </>
  )
}
