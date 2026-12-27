import { useState, type FormEvent } from 'react'
import { api } from '@/lib/api'
import type { Answer, Citation } from '@/lib/types'
import Quote from './Quote'
import Working from './Working'

type Asked = {
  question: string
  answer: Answer | null // null while waiting
  problem: string
}

type Props = {
  researchId: string
  citation: Citation | null
  onOpen: (citation: Citation) => void
}

export default function QuestionBox({ researchId, citation, onOpen }: Props) {
  const [text, setText] = useState('')
  const [asked, setAsked] = useState<Asked | null>(null)
  const isWaiting = asked !== null && !asked.answer && !asked.problem

  async function submit(event: FormEvent) {
    event.preventDefault()
    const question = text.trim()
    if (!question || isWaiting) return
    setText('')
    setAsked({ question, answer: null, problem: '' })
    try {
      setAsked({ question, answer: await api.ask(researchId, question), problem: '' })
    } catch (error) {
      setAsked({ question, answer: null, problem: error instanceof Error ? error.message : 'It could not be answered.' })
    }
  }

  return (
    <div className="ask">
      {asked && (
        <div className="answer" aria-live="polite">
          <p>
            <strong>{asked.question}</strong>
          </p>
          {isWaiting ? (
            <Working>Looking in the pages that were read…</Working>
          ) : (
            <p>{asked.answer?.answer ?? asked.problem}</p>
          )}
          {asked.answer?.citations.map((quoted, index) => (
            <Quote key={index} citation={quoted} isOpen={citation === quoted} onOpen={onOpen} />
          ))}
        </div>
      )}
      <form onSubmit={submit}>
        <label htmlFor="question">Ask about this review</label>
        <div className="ask-row">
          <input
            id="question"
            value={text}
            onChange={(event) => setText(event.target.value)}
            placeholder="When are the borrowings due?"
          />
          <button className="main" disabled={!text.trim() || isWaiting}>
            Ask
          </button>
        </div>
      </form>
    </div>
  )
}
