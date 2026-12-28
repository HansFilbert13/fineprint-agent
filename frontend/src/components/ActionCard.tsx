import { useState } from 'react'
import type { Card } from '@/lib/types'
import Working from './Working'

type Props = {
  card: Card
  onApprove: (maySendNames: boolean) => Promise<void>
  onCancel: () => Promise<void>
}

/** What the agent wants to change. Only the user's click on Approve does it. */
export default function ActionCard({ card, onApprove, onCancel }: Props) {
  const [isAllowed, setIsAllowed] = useState(false) // to send the names in the files
  const [isBusy, setIsBusy] = useState(false)

  async function press(action: () => Promise<void>) {
    setIsBusy(true) // so a second click does nothing
    await action()
    setIsBusy(false)
  }

  return (
    <section className={`action-card is-${card.status}`} aria-label={card.title}>
      <h3>{card.title}</h3>
      <p>{card.effect}</p>
      {card.uses_credit && card.status === 'waiting' && <p className="hint">Uses credit.</p>}
      {card.problem && (
        <p className="problem" role="alert">
          {card.problem}
        </p>
      )}

      {card.status === 'waiting' && !isBusy && (
        <>
          {card.asks_names && (
            <label className="allow">
              <input type="checkbox" checked={isAllowed} onChange={(event) => setIsAllowed(event.target.checked)} />
              <span>The online model will see every name in these files. I am allowed to send them.</span>
            </label>
          )}
          <div className="actions">
            <button className="main" disabled={card.asks_names && !isAllowed} onClick={() => press(() => onApprove(isAllowed))}>
              Approve
            </button>
            <button className="quiet" onClick={() => press(onCancel)}>
              Cancel
            </button>
          </div>
        </>
      )}
      {(isBusy || card.status === 'working') && <Working>Please wait…</Working>}
      {!isBusy && card.status in DONE && <p className="card-state">{DONE[card.status as keyof typeof DONE]}</p>}
    </section>
  )
}

const DONE = { approved: 'Approved by you', cancelled: 'Cancelled', failed: 'Not done' }
