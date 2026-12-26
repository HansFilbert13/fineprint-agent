import { useLayoutEffect, useRef, useState } from 'react'
import { api } from '@/lib/api'
import type { Step, StepPart } from '@/lib/types'
import { count } from '@/lib/words'

type Props = {
  researchId: string
  steps: Step[]
}

/** Everything the agent did, newest last. Closed it is one line. Each step opens to show what was sent. */
export default function ActivityLog({ researchId, steps }: Props) {
  const box = useRef<HTMLOListElement>(null)
  const isAtEnd = useRef(true)
  const failed = steps.filter((step) => step.failed).length

  function follow() {
    // Stay where a person scrolled to, and do not move a step they have opened.
    if (!box.current || !isAtEnd.current || box.current.querySelector('details[open]')) return
    box.current.scrollTop = box.current.scrollHeight
  }

  useLayoutEffect(follow, [steps.length])

  return (
    <details className="log" onToggle={follow}>
      <summary>
        Ran {count(steps.length, 'step')}
        {failed > 0 && <span className="failed">{failed} failed</span>}
      </summary>
      <ol
        ref={box}
        onScroll={({ currentTarget: list }) => {
          isAtEnd.current = list.scrollHeight - list.scrollTop - list.clientHeight < 40
        }}
      >
        {steps.map((step, index) => (
          <li key={index}>
            <StepRow researchId={researchId} step={step} number={index + 1} />
          </li>
        ))}
      </ol>
    </details>
  )
}

function StepRow({ researchId, step, number }: { researchId: string; step: Step; number: number }) {
  const [parts, setParts] = useState<StepPart[] | null>(null)
  const [problem, setProblem] = useState('')

  /** The details can be long, so they are fetched when the step is opened. */
  async function load() {
    if (parts) return
    setProblem('')
    try {
      setParts(await api.getStep(researchId, number))
    } catch (error) {
      setProblem(error instanceof Error ? error.message : 'The details could not be loaded.')
    }
  }

  const facts = [
    { model: 'Model call', tool: 'Tool call', code: 'Done by code, without the model' }[step.kind],
    step.seconds !== null && `${step.seconds} seconds`,
    step.tokens && `${step.tokens.input.toLocaleString('en')} tokens in, ${step.tokens.output.toLocaleString('en')} out`,
  ].filter(Boolean)

  return (
    <details onToggle={(event) => event.currentTarget.open && load()}>
      <summary>
        <span className="step-number">{number}</span>
        {step.text}
        {step.failed && <span className="failed">Failed</span>}
      </summary>
      <div className="step-details">
        <p className="hint">{facts.join(' · ')}</p>
        {problem && <p className="hint">{problem}</p>}
        {!parts && !problem && <p className="hint">Loading…</p>}
        {parts?.map((part) => <CodeBlock key={part.title} part={part} />)}
      </div>
    </details>
  )
}

function CodeBlock({ part }: { part: StepPart }) {
  const [isCopied, setIsCopied] = useState(false)

  async function copy() {
    await navigator.clipboard.writeText(part.text)
    setIsCopied(true)
    window.setTimeout(() => setIsCopied(false), 2000)
  }

  return (
    <div className="code">
      <div className="code-top">
        <strong>{part.title}</strong>
        <button onClick={copy}>{isCopied ? 'Copied' : 'Copy'}</button>
      </div>
      <pre tabIndex={0}>{part.text}</pre>
    </div>
  )
}
