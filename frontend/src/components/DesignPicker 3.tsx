import Image from 'next/image'
import { useState } from 'react'
import { DESIGNS } from '@/lib/designs'
import Working from './Working'

type Props = {
  chosen: string // empty if the files have none of these designs
  onChoose: (design: string) => void | Promise<void>
  note?: string
}

/** Pictures of the designs. A design changes how the memo and the slides look, never what they say. */
export default function DesignPicker({ chosen, onChoose, note = 'The content is the same in every design.' }: Props) {
  const [making, setMaking] = useState('')
  const about = DESIGNS.find((design) => design.id === chosen)?.about

  const hint = about ? `${about}. ${note}` : 'Choose a design to make the files again.'

  async function choose(id: string) {
    setMaking(id)
    await onChoose(id)
    setMaking('')
  }

  return (
    <fieldset className="designs">
      <legend className="field-name">Design</legend>
      <div className="designs-grid">
        {DESIGNS.map(({ id, name }) => (
          <button
            key={id}
            type="button"
            className="design"
            aria-pressed={id === (making || chosen)}
            disabled={making !== ''}
            onClick={() => id !== chosen && choose(id)}
          >
            <Image src={`/designs/${id}.png`} alt="" width="320" height="180" unoptimized />
            {name}
          </button>
        ))}
      </div>
      {making ? <Working>Making the files in this design…</Working> : <p className="hint">{hint}</p>}
    </fieldset>
  )
}
