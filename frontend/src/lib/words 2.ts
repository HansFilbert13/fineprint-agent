import type { Status } from './types'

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
