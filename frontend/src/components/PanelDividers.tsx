import { useEffect, useRef, type KeyboardEvent, type PointerEvent } from 'react'
import { smoothly } from '@/lib/motion'
import { fit, type Side, type Sizes } from '@/lib/panels'

type Props = {
  sizes: Sizes | null // null: the user has not changed them
  onSizes: (sizes: Sizes | null) => void
}

const STEP = 24
const ABOUT: Record<Side, string> = { left: 'Width of the sources panel', right: 'Width of the studio panel' }

/** The two lines between the panels. Drag one to change the widths, or double-click it to go back to how it was. */
export default function PanelDividers({ sizes, onSizes }: Props) {
  return (['left', 'right'] as const).map((side) => <Divider key={side} side={side} sizes={sizes} onSizes={onSizes} />)
}

function Divider({ side, onSizes }: Props & { side: Side }) {
  const line = useRef<HTMLDivElement>(null)
  const drag = useRef<{ x: number; from: Sizes; now: Sizes | null } | null>(null)

  useEffect(() => {
    if (line.current) tell(line.current, side)
  })

  function start(event: PointerEvent<HTMLDivElement>) {
    if (event.button !== 0) return
    event.preventDefault() // or the text in the panels gets selected
    event.currentTarget.setPointerCapture(event.pointerId)
    drag.current = { x: event.clientX, from: measure(event.currentTarget), now: null }
  }

  // The panels follow the pointer without React, because drawing all three again for each step is slow.
  function move(event: PointerEvent<HTMLDivElement>) {
    const held = drag.current
    if (!held || (event.clientX === held.x && !held.now)) return
    held.now = change(event.currentTarget, held.from, side, event.clientX - held.x)
    const workspace = event.currentTarget.parentElement!
    workspace.classList.add('sized')
    workspace.style.setProperty('--left', `${held.now.left}%`)
    workspace.style.setProperty('--right', `${held.now.right}%`)
  }

  function stop() {
    if (drag.current?.now) onSizes(drag.current.now)
    drag.current = null
  }

  function press(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === 'Enter') return smoothly(() => onSizes(null))
    if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return
    event.preventDefault()
    const by = event.key === 'ArrowLeft' ? -STEP : STEP
    onSizes(change(event.currentTarget, measure(event.currentTarget), side, by))
  }

  return (
    <div
      ref={line}
      className={`divider ${side}`}
      role="separator"
      aria-orientation="vertical"
      aria-label={ABOUT[side]}
      tabIndex={0}
      title="Drag to change the width. Double-click to reset."
      onPointerDown={start}
      onPointerMove={move}
      onPointerUp={stop}
      onLostPointerCapture={stop}
      onDoubleClick={() => smoothly(() => onSizes(null))}
      onKeyDown={press}
    />
  )
}

/** How wide the workspace is inside its padding. */
function roomOf(line: HTMLElement) {
  const style = getComputedStyle(line.parentElement!)
  return line.parentElement!.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight)
}

function measure(line: HTMLElement): Sizes {
  const panels = line.parentElement!.querySelectorAll<HTMLElement>(':scope > .panel')
  const share = (panel: HTMLElement) => (panel.getBoundingClientRect().width / roomOf(line)) * 100
  return { left: share(panels[0]), right: share(panels[2]) }
}

function change(line: HTMLElement, from: Sizes, side: Side, by: number): Sizes {
  return fit(from, side, side === 'left' ? by : -by, roomOf(line))
}

/** The width in percent, for screen readers. */
function tell(line: HTMLElement, side: Side) {
  line.setAttribute('aria-valuenow', String(Math.round(measure(line)[side])))
}
