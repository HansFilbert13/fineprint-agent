import { flushSync } from 'react-dom'

/** Change what the panels show, and let the browser move them to their new places. Without motion for people who asked for less. */
export function smoothly(change: () => void) {
  const isStill = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  if (isStill || !document.startViewTransition) return change()
  const transition = document.startViewTransition(() => flushSync(change))
  // A second click ends the first move early. That is fine.
  transition.ready.catch(() => {})
  transition.finished.catch(() => {})
}
