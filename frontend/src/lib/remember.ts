// Keeps the open review when the page is refreshed. A review costs time and API
// credit, so it must not be lost. The browser forgets it when the tab is closed.
import type { Case } from './types'

const KEY = 'fineprint-open'
const IS_SAMPLE = process.env.NEXT_PUBLIC_SAMPLE === '1' // a saved run costs nothing, so it just starts again

type Open = { borrower: Case; runId: string }

export function remember(open: Open | null) {
  if (IS_SAMPLE) return
  if (open) sessionStorage.setItem(KEY, JSON.stringify(open))
  else sessionStorage.removeItem(KEY)
}

export function remembered(): Open | null {
  if (IS_SAMPLE) return null
  try {
    return JSON.parse(sessionStorage.getItem(KEY) ?? 'null')
  } catch {
    return null
  }
}
