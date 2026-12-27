import type { Claim, Handling, Status } from './types'

/** "gearing_after_loan_high" becomes "Gearing after loan high". */
export function readable(name: string): string {
  const words = name.replaceAll('_', ' ')
  return words.charAt(0).toUpperCase() + words.slice(1)
}

export const STATUS_WORDS: Record<Status, string> = {
  verified: 'Verified',
  single_source: 'Single source',
  contradicted: 'Contradicted',
  unverifiable: 'Cannot verify',
}

export function count(number: number, word: string): string {
  return `${number} ${word}${number === 1 ? '' : 's'}`
}

/** "26 Dec 2026", in the time zone of the reader. */
export function shortDate(iso: string): string {
  return new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
}

/** "p.3 table 2" becomes "page 3, table 2". */
export function placeWords(locator: string): string {
  return locator.replace(/^p\.(\d+)/, 'page $1').replace(/ table (\d+)$/, ', table $1')
}

/** Who looked at a claim. The memo and the slides say "the reviewer" instead of "you", see case.py. */
export const CHECKED_WORDS: Record<Handling, string> = {
  ask: 'Checked by you',
  unsure: 'Not fully confirmed',
  kept: 'Kept automatically',
}

/** Claims from before there were questions were all shown to a person. */
export function handlingOf(claim: Claim | undefined): Handling {
  return claim?.handling ?? 'ask'
}
