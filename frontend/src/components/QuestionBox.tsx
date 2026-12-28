import { useEffect, useRef, useState, type FormEvent } from 'react'
import { api, message } from '@/lib/api'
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

const EXAMPLES = ['When are the borrowings due?', 'Why did revenue change?', 'Which assets are pledged?']

/** The chat about a finished review. The questions stay until the page is closed. */
export default function QuestionBox({ researchId, citation, onOpen }: Props) {
  const [text, setText] = useState('')
  const [asked, setAsked] = useState<Asked[]>([])
  const end = useRef<HTMLDivElement>(null)
  const last = asked.at(-1)
  const isWaiting = last !== undefined && !last.answer && !last.problem

  // Show the newest question, and its answer once it is there.
  useEffect(() => {
    if (last) end.current?.scrollIntoView({ block: 'nearest' })
  }, [last])

  async function ask(question: string) {
    if (!question || isWaiting) return
    setText('')
    setAsked([...asked, { question, answer: null, problem: '' }])
    let result: Asked
    try {
      result = { question, answer: await api.ask(researchId, question), problem: '' }
    } catch (error) {
      result = { question, answer: null, problem: message(error) }
    }
    setAsked([...asked, result]) // nothing else can be asked while this one waits
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    ask(text.trim())
  }

  return (
    <div className="chat">
      <div className="messages" aria-live="polite">
        {asked.length === 0 && (
          <div className="chat-start">
            <h2>Ask about this review</h2>
            <p>The agent answers from the pages it has read, and shows the quote each time.</p>
            <div className="actions">
              {EXAMPLES.map((example) => (
                <button key={example} className="quiet" onClick={() => ask(example)}>
                  {example}
                </button>
              ))}
            </div>
          </div>
        )}
        {asked.map(({ question, answer, problem }, index) => (
          <div className="exchange" key={index}>
            <p className="question">{question}</p>
            {!answer && !problem && <Working>Looking in the pages that were read…</Working>}
            {(answer || problem) && <p className={problem ? 'problem' : ''}>{answer?.answer ?? problem}</p>}
            {answer && answer.citations.length > 0 && (
              <details className="references">
                <summary>References ({answer.citations.length})</summary>
                {answer.citations.map((quoted, number) => (
                  <Quote key={number} citation={quoted} isOpen={citation === quoted} onOpen={onOpen} />
                ))}
              </details>
            )}
          </div>
        ))}
        <div ref={end} />
      </div>
      <form className="ask" onSubmit={submit}>
        <div className="ask-row">
          <input
            aria-label="Your question"
            value={text}
            maxLength={500}
            onChange={(event) => setText(event.target.value)}
            placeholder="Ask about this review"
          />
          <button className="main" disabled={!text.trim() || isWaiting}>
            Ask
          </button>
        </div>
      </form>
    </div>
  )
}
