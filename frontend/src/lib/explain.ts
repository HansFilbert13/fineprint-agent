// Finds what matters in a sentence of the agent, so the screens can mark it. It never changes the words of the agent,
// except for the names of figures in a calculated result, which are written out the same way as in the memo.

export type Calculated = {
  title: string
  result: string
  limit: string // "below 1.0"
  figures: { name: string; value: string }[]
  note: string
}

const RESULT = /^(.+?): (.+?) \(flagged when (.+?)\)(?:, (.+?))?\. Figures: (.*?)\.(?=\s|$)([^]*)$/
const SIGNS: [string, string][] = [['<=', 'at most'], ['>=', 'at least'], ['<', 'below'], ['>', 'above']]

/** Take apart the sentence that the ratio step writes. Null if it is another sentence. See split_result in case.py. */
export function calculated(text: string): Calculated | null {
  const found = RESULT.exec(text.trim())
  if (!found) return null
  const [, title, result, rawLimit, reason, figures, note] = found
  let limit = rawLimit
  if (result.includes('%')) limit = limit.replace(/\d+(?:\.\d+)?/, (number) => `${Math.round(Number(number) * 100)}%`)
  for (const [sign, word] of SIGNS) {
    if (limit.startsWith(sign)) {
      limit = `${word} ${limit.slice(sign.length).trim()}`
      break
    }
  }
  return {
    title,
    result: reason ? `${result} (${reason})` : result,
    limit,
    figures: [...figures.matchAll(/([a-z][a-z ]*?) (-?\d[\d,]*(?:\.\d+)?)(?=, |$)/g)].map(([, name, value]) => ({
      name: figureName(name),
      value,
    })),
    note: note.trim(),
  }
}

/** One line for a claim: "Low current ratio: 0.919" for a calculated one, or the claim itself. */
export function headline(text: string): string {
  const found = calculated(text)
  return found ? `${found.title}: ${found.result}` : text
}

function figureName(name: string): string {
  const isLastYear = name.startsWith('prior ')
  const plain = name
    .replace(/^prior /, '')
    .replace('depreciation amortisation', 'depreciation')
    .replace('ebit', 'operating profit')
    .replace('percent', 'share (%)')
  return `${plain.charAt(0).toUpperCase()}${plain.slice(1)}${isLastYear ? ' last year' : ''}`
}

export type Piece = { text: string; isFigure: boolean; isPoint: boolean }

const FIGURE = /(?:(?:HK|US)\$|RMB ?)\d[\d,]*(?:\.\d+)?(?: (?:thousand|million|billion))?|\d[\d,]*(?:\.\d+)?%|\d{1,3}(?:,\d{3})+(?:\.\d+)?/g
const SENTENCE_END = /(?<=[\p{L}\d%)”][.!?])(?<!\b(?:Mr|Mrs|Ms|Dr|No|Ltd|Co|Inc)\.)\s+(?=[A-Z“])/u
const TURN = /\b(?:but|while|whereas|although)\b/i // what follows is what the other document shows
const HOWEVER = /\bhowever\b/i
const MISSING = /\b(?:does|do|did|is|are|was|were) not\b|\bno longer\b/i

/** The words of an explanation, cut at each figure and at the main point. */
export function pieces(text: string): Piece[] {
  const [from, to] = mainPoint(text)
  const cuts = new Set([0, from, to, text.length])
  const figures = [...text.matchAll(FIGURE)].map((match) => [match.index, match.index + match[0].length])
  for (const [start, end] of figures) cuts.add(start).add(end)
  const places = [...cuts].sort((a, b) => a - b)
  return places.slice(0, -1).map((start, index) => ({
    text: text.slice(start, places[index + 1]),
    isFigure: figures.some(([first, last]) => first <= start && start < last),
    isPoint: from <= start && start < to,
  }))
}

/** Where the main point starts and ends. Two zeros if nothing stands out, because a wrong highlight is worse than none. */
function mainPoint(text: string): [number, number] {
  const sentences: { from: number; words: string }[] = []
  let from = 0
  for (const words of text.split(SENTENCE_END)) {
    from = text.indexOf(words, from)
    sentences.push({ from, words })
    from += words.length
  }
  for (const { from: start, words } of sentences) {
    const turn = TURN.exec(words)
    // At the start of a sentence, the point comes after the comma: "Although it says so, ..."
    if (turn && turn.index > 0) return [start + turn.index, start + words.length]
    if (HOWEVER.test(words)) return [start, start + words.length]
  }
  const hasFigure = (words: string) => words.match(FIGURE) !== null
  const best =
    sentences.find(({ words }) => MISSING.test(words)) ??
    (sentences.length > 1 ? sentences.find(({ words }) => hasFigure(words)) : undefined)
  return best ? [best.from, best.from + best.words.length] : [0, 0]
}
