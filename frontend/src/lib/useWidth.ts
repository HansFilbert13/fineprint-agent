import { useEffect, useRef, useState } from 'react'

const REST = 200

/** The width of a box now, and the width once it stops changing. Drawing a PDF again for each step of a drag is slow. */
export function useWidth<Box extends HTMLElement>() {
  const frame = useRef<Box>(null)
  const [width, setWidth] = useState(0)
  const [settled, setSettled] = useState(0)

  useEffect(() => {
    if (!frame.current) return
    const watcher = new ResizeObserver(([entry]) => setWidth(Math.floor(entry.contentRect.width)))
    watcher.observe(frame.current)
    return () => watcher.disconnect()
  }, [])

  useEffect(() => {
    if (!width) return
    const timer = window.setTimeout(() => setSettled(width), REST)
    return () => window.clearTimeout(timer)
  }, [width])

  return { frame, width, settled: settled || width }
}
