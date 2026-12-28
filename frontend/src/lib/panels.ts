export type Side = 'left' | 'right'
export type Sizes = Record<Side, number> // in percent, so they follow the window. The middle gets the rest.
export type View = 'overview' | 'reading' | 'viewing' | 'searching'

// The same in globals.css, which holds them when the window gets smaller.
const SIDE_MIN = 230
const MIDDLE_MIN = 400
const GAPS = 24

const KEY = 'panel-sizes'

/** Make one side wider or narrower. The middle gives or takes the room, and nothing gets too narrow to read. */
export function fit(from: Sizes, side: Side, by: number, room: number): Sizes {
  const other = side === 'left' ? 'right' : 'left'
  const most = room - GAPS - MIDDLE_MIN - (from[other] / 100) * room
  const width = Math.max(SIDE_MIN, Math.min(most, (from[side] / 100) * room + by))
  return { ...from, [side]: (width / room) * 100 }
}

/** The widths from last time. Each view has its own, because an open file needs more room. */
export function savedSizes(): Partial<Record<View, Sizes>> {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? '{}') ?? {}
  } catch {
    return {}
  }
}

export function saveSizes(sizes: Partial<Record<View, Sizes>>) {
  try {
    localStorage.setItem(KEY, JSON.stringify(sizes))
  } catch {
    // Then they last until the page is closed.
  }
}
