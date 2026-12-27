import Image from 'next/image'
import { useEffect, useId, useRef, useState } from 'react'
import { DESIGN_GROUPS, DESIGNS } from '@/lib/designs'
import Working from './Working'

type Props = {
  chosen: string // empty if the files have none of these designs
  onChoose: (design: string) => void | Promise<void>
  note?: string
}

/** A menu with a picture of each design. A design changes how the memo and the slides look, never what they say. */
export default function DesignPicker({ chosen, onChoose, note = 'The content is the same in every design.' }: Props) {
  const [isOpen, setIsOpen] = useState(false)
  const [making, setMaking] = useState('')
  const id = useId()
  const menu = useRef<HTMLDivElement>(null)
  const button = useRef<HTMLButtonElement>(null)
  const current = DESIGNS.find((design) => design.id === (making || chosen))

  // Show the design that is chosen now, not always the top of the menu.
  useEffect(() => {
    const [box, picked] = [menu.current, menu.current?.querySelector<HTMLElement>('[aria-pressed="true"]')]
    if (isOpen && box && picked) box.scrollTop = picked.offsetTop - box.clientHeight / 2
  }, [isOpen])

  async function choose(next: string) {
    setIsOpen(false)
    button.current?.focus()
    if (next === chosen) return
    setMaking(next)
    await onChoose(next)
    setMaking('')
  }

  return (
    <div
      className="designs"
      role="group"
      aria-labelledby={id}
      onKeyDown={(event) => {
        if (event.key !== 'Escape' || !isOpen) return
        event.preventDefault() // only close the menu, not the window it is in
        event.stopPropagation()
        setIsOpen(false)
        button.current?.focus()
      }}
    >
      <span className="field-name" id={id}>
        Design
      </span>
      <button
        type="button"
        ref={button}
        className="design-button"
        aria-expanded={isOpen}
        disabled={making !== ''}
        onClick={() => setIsOpen(!isOpen)}
      >
        {current && <Image src={`/designs/${current.id}.png`} alt="" width="320" height="180" unoptimized />}
        <span>
          <strong>{current?.name ?? 'Choose a design'}</strong>
          <small>{current?.about ?? 'The files are made again'}</small>
        </span>
      </button>

      {isOpen && (
        <div className="design-menu" ref={menu}>
          {DESIGN_GROUPS.map(({ title, designs }) => (
            <section key={title} aria-label={title}>
              <h4>{title}</h4>
              <div className="designs-grid">
                {designs.map((design) => (
                  <button
                    key={design.id}
                    type="button"
                    className="design"
                    title={design.about}
                    aria-pressed={design.id === chosen}
                    onClick={() => choose(design.id)}
                  >
                    <Image src={`/designs/${design.id}.png`} alt="" width="320" height="180" unoptimized />
                    {design.name}
                  </button>
                ))}
              </div>
            </section>
          ))}
        </div>
      )}
      {making ? <Working>Making the files in this design…</Working> : <p className="hint">{note}</p>}
    </div>
  )
}
