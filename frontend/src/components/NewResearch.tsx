import { useRouter } from 'next/navigation'
import { useState, type FormEvent } from 'react'
import { AGENTS } from '@/lib/agents'
import { api, message } from '@/lib/api'
import { DEFAULT_DESIGN } from '@/lib/designs'
import type { Agent, OutputKind } from '@/lib/types'
import DesignPicker from './DesignPicker'
import Window from './Window'

const OUTPUTS: { kind: OutputKind; name: string }[] = [
  { kind: 'memo', name: 'Credit memo (Word)' },
  { kind: 'slides', name: 'Slides (PowerPoint)' },
]

/** Asks what is needed before the first file: a name, the agent and what it should make. */
export default function NewResearch({ onClose }: { onClose: () => void }) {
  const router = useRouter()
  const [name, setName] = useState('')
  const [agent, setAgent] = useState<Agent>('credit')
  const [outputs, setOutputs] = useState<OutputKind[]>(['memo', 'slides'])
  const [design, setDesign] = useState(DEFAULT_DESIGN)
  const [isCreating, setIsCreating] = useState(false)
  const [problem, setProblem] = useState('')

  function toggle(kind: OutputKind) {
    setProblem('')
    setOutputs(outputs.includes(kind) ? outputs.filter((other) => other !== kind) : [...outputs, kind])
  }

  async function create(event: FormEvent) {
    event.preventDefault()
    if (!outputs.length) return setProblem('Choose at least one output.')
    setIsCreating(true)
    try {
      const research = await api.createResearch({ name, agent, outputs, design })
      router.push(`/research/${research.id}`)
    } catch (error) {
      setProblem(message(error))
      setIsCreating(false)
    }
  }

  return (
    <Window title="New research" onClose={onClose}>
      <form onSubmit={create}>
        <label className="field-name" htmlFor="name">
          Name
        </label>
        <input
          id="name"
          className="field"
          value={name}
          maxLength={100}
          autoComplete="off"
          placeholder="For example, Chi Ho loan"
          onChange={(event) => setName(event.target.value)}
        />

        <fieldset>
          <legend className="field-name">Agent</legend>
          <div className="agents">
            {AGENTS.map(({ id, name: title, does }) => (
              <label key={title} className={id ? 'agent' : 'agent later'}>
                <input
                  type="radio"
                  name="agent"
                  disabled={!id}
                  checked={id === agent}
                  onChange={() => id && setAgent(id)}
                />
                <span className="agent-name">
                  {title}
                  {!id && <span className="tag">Coming soon</span>}
                </span>
                <small>{does}</small>
              </label>
            ))}
          </div>
        </fieldset>

        <fieldset aria-describedby="new-problem">
          <legend className="field-name">Output</legend>
          <div className="choices">
            {OUTPUTS.map(({ kind, name: title }) => (
              <label key={kind}>
                <input type="checkbox" checked={outputs.includes(kind)} onChange={() => toggle(kind)} />
                {title}
              </label>
            ))}
          </div>
        </fieldset>

        <DesignPicker chosen={design} onChoose={setDesign} note="You can change it later." />

        <p id="new-problem" className="problem" aria-live="polite">
          {problem}
        </p>
        <div className="actions end">
          <button type="button" className="quiet" onClick={onClose}>
            Cancel
          </button>
          <button className="main" disabled={isCreating}>
            Create
          </button>
        </div>
      </form>
    </Window>
  )
}
