import { useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { api, message } from '@/lib/api'
import type { Privacy } from '@/lib/types'
import { count } from '@/lib/words'
import Working from './Working'

const KINDS: Record<string, string> = {
  PERSON: 'People',
  COMPANY: 'Companies',
  BANK: 'Banks',
  ADDRESS: 'Addresses',
  PHONE: 'Phone numbers',
  EMAIL: 'Email addresses',
  WEBSITE: 'Websites',
  ACCOUNT: 'Bank accounts',
  ID: 'ID and registration numbers',
  STOCK_CODE: 'Stock codes',
  NAME: 'Other names and words we do not know',
}

type Props = {
  researchId: string
  sendsTo: string // who gets the text
  warning: ReactNode // shown while names are not hidden
  onChoice: (hideNames: boolean) => void
  onBusy: (isBusy: boolean) => void // true until the choice is saved, so a review cannot start with the old one
}

/** Hide names from the model or not, and which ones. Code cannot find every name, so a person checks the list. */
export default function PrivacyBox({ researchId, sendsTo, warning, onChoice, onBusy }: Props) {
  const [privacy, setPrivacy] = useState<Privacy | null>(null)
  const [word, setWord] = useState('')
  const [isSaving, setIsSaving] = useState(false)
  const [problem, setProblem] = useState('')

  useEffect(() => {
    let closed = false
    api.getPrivacy(researchId).then(
      (found) => !closed && setPrivacy(found),
      (error) => !closed && setProblem(message(error)),
    )
    return () => {
      closed = true
    }
  }, [researchId])

  const isOn = privacy?.hide_names ?? true
  const mine = privacy?.also_hide ?? []
  const found = privacy?.found.filter((item) => !mine.includes(item.text)) ?? []

  async function save(hideNames: boolean, words: string[]) {
    setIsSaving(true)
    onBusy(true)
    setProblem('')
    try {
      const saved = await api.choosePrivacy(researchId, hideNames, words)
      setPrivacy(saved)
      if (saved.hide_names !== isOn) onChoice(saved.hide_names)
      setWord('')
    } catch (error) {
      setProblem(message(error))
    }
    setIsSaving(false)
    onBusy(false)
  }

  function add(event: FormEvent) {
    event.preventDefault()
    if (word.trim().length < 2) return setProblem('Type at least two letters.')
    save(true, [...mine, word])
  }

  return (
    <div className="privacy">
      <label className="switch">
        <span>Hide names from the model</span>
        <input
          type="checkbox"
          role="switch"
          checked={isOn}
          disabled={!privacy || isSaving}
          onChange={(event) => save(event.target.checked, mine)}
        />
      </label>

      {isOn ? (
        <p className="hint">
          {sendsTo} gets codes such as [PERSON_1] instead. Figures are not hidden.
        </p>
      ) : (
        warning
      )}
      {problem && (
        <p className="problem" role="alert">
          {problem}
        </p>
      )}

      {isOn && !privacy && !problem && <Working>Looking for names in the files…</Working>}
      {isOn && privacy && (
        <details>
          <summary>{count(privacy.found.length, 'name')} and details hidden</summary>
          <p className="hint">Code cannot find every name, so please check the list.</p>

          {Object.entries(KINDS).map(([kind, title]) => {
            const words = found.filter((item) => item.kind === kind)
            return (
              words.length > 0 && (
                <div key={kind}>
                  <h3>{title}</h3>
                  <ul className="tags">
                    {words.map((item) => (
                      <li className="tag" key={item.text}>
                        {item.text}
                      </li>
                    ))}
                  </ul>
                </div>
              )
            )
          })}

          {mine.length > 0 && (
            <div>
              <h3>Added by you</h3>
              <ul className="tags">
                {mine.map((text) => (
                  <li className="tag mine" key={text}>
                    {text}
                    <button
                      aria-label={`Stop hiding ${text}`}
                      disabled={isSaving}
                      onClick={() => save(true, mine.filter((other) => other !== text))}
                    >
                      ×
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <form onSubmit={add}>
            <label htmlFor="also-hide">Is a name missing?</label>
            <div className="ask-row">
              <input
                id="also-hide"
                className="field"
                value={word}
                maxLength={100}
                autoComplete="off"
                onChange={(event) => setWord(event.target.value)}
              />
              <button className="quiet" disabled={isSaving}>
                Hide it
              </button>
            </div>
          </form>
        </details>
      )}
    </div>
  )
}
