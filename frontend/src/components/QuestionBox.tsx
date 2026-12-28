import { useEffect, useRef, useState, type FormEvent } from 'react'
import { api, message as words } from '@/lib/api'
import type { Chat, Citation, Message, Research, Settings } from '@/lib/types'
import { waitingFor } from '@/lib/waiting'
import ActionCard from './ActionCard'
import Quote from './Quote'
import Working from './Working'

type Props = {
  research: Research
  settings: Settings | null
  citation: Citation | null
  onOpen: (citation: Citation) => void
  onResearch: (research: Research) => void // an approved card can change it
}

const EXAMPLES = ['When are the borrowings due?', 'Why did revenue change?', 'Which assets are pledged?']

/** The chat with the agent. Every message is saved on the server, so it is still here next time. */
export default function QuestionBox({ research, settings, citation, onOpen, onResearch }: Props) {
  const researchId = research.id
  const [text, setText] = useState('')
  const [messages, setMessages] = useState<Message[] | null>(null) // null until they are loaded
  const [sending, setSending] = useState('') // the message that waits for an answer
  const [problem, setProblem] = useState('')
  const [isAllowed, setIsAllowed] = useState(false) // to send the names in the chat
  // A review from before the chat was saved has no answer to this yet, so it is asked here, once.
  const mustAllow = Boolean(settings?.sends_to) && !research.is_example && !research.chat_allowed
  const canSend = settings !== null && (!mustAllow || isAllowed)
  const end = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let closed = false
    api.getChat(researchId).then(
      (chat) => !closed && setMessages(chat.messages),
      (error) => !closed && setProblem(words(error)),
    )
    return () => {
      closed = true
    }
  }, [researchId])

  // Show the newest message.
  useEffect(() => {
    if (messages?.length || sending) end.current?.scrollIntoView({ block: 'nearest' })
  }, [messages, sending])

  /** Do something that gives back the whole chat. False if it did not work. */
  async function change(action: () => Promise<Chat>): Promise<boolean> {
    setProblem('')
    try {
      const chat = await action()
      setMessages(chat.messages)
      onResearch(chat.research)
      return true
    } catch (error) {
      setProblem(words(error))
      return false
    }
  }

  async function ask(question: string) {
    if (!question || sending || !canSend) return
    setText('')
    setSending(question)
    if (!(await change(() => api.sendMessage(researchId, question, mustAllow && isAllowed)))) setText(question) // so it can be sent again
    setSending('')
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    ask(text.trim())
  }

  return (
    <div className="chat">
      <div className="messages" aria-live="polite">
        {messages?.length === 0 && !sending && (
          <div className="chat-start">
            <h2>Ask about this review</h2>
            <p>The agent answers from the pages it has read, and shows the quote each time.</p>
            <div className="actions">
              {EXAMPLES.map((example) => (
                <button key={example} className="quiet" disabled={!canSend} onClick={() => ask(example)}>
                  {example}
                </button>
              ))}
            </div>
          </div>
        )}
        {messages?.map(({ number, role, text: said, citations, based_on, card, is_problem }) => (
          <div className={`message from-${role}`} key={number}>
            <p className={is_problem ? 'problem' : ''}>{said}</p>
            {citations.length > 0 && (
              <details className="references">
                <summary>References ({citations.length})</summary>
                {citations.map((quoted, index) => (
                  <Quote key={index} citation={quoted} isOpen={citation === quoted} onOpen={onOpen} />
                ))}
              </details>
            )}
            {based_on.length > 0 && <p className="hint">From the review: {based_on.join(', ')}</p>}
            {card && (
              <ActionCard
                card={card}
                onApprove={async (maySendNames) => {
                  await change(() => api.approveCard(researchId, number, maySendNames))
                }}
                onCancel={async () => {
                  await change(() => api.cancelCard(researchId, number))
                }}
              />
            )}
          </div>
        ))}
        {sending && (
          <>
            <div className="message from-user">
              <p>{sending}</p>
            </div>
            <div className="message from-agent">
              <Working>{waitingFor(sending)}</Working>
            </div>
          </>
        )}
        {problem && (
          <p className="message problem" role="alert">
            {problem}
          </p>
        )}
        <div ref={end} />
      </div>
      <form className="ask" onSubmit={submit}>
        {mustAllow && (
          <label className="allow">
            <input type="checkbox" checked={isAllowed} onChange={(event) => setIsAllowed(event.target.checked)} />
            <span>{settings?.sends_to} will see this chat and the names in it. I am allowed to send them.</span>
          </label>
        )}
        <div className="ask-row">
          <input
            aria-label="Your question"
            value={text}
            maxLength={2000}
            onChange={(event) => setText(event.target.value)}
            placeholder="Ask about this review"
          />
          <button className="main" disabled={!text.trim() || sending !== '' || !canSend}>
            Ask
          </button>
        </div>
      </form>
    </div>
  )
}
