/** The part of a piece that belongs to the quote: from one letter up to another. */
export type Part = { from: number; to: number }

/** Which letters on a page make up the quote, by piece of text. Empty if it is not there.
 *
 * A PDF stores a line as several pieces, so spaces are ignored on both sides.
 */
export function findQuote(pieces: string[], quote: string): Map<number, Part> {
  const found = new Map<number, Part>()
  const wanted = letters(quote)
    .map((letter) => letter.text)
    .join('')
  if (!wanted) return found

  let page = ''
  const places: { piece: number; from: number; to: number }[] = [] // one for each letter in page
  pieces.forEach((text, piece) => {
    for (const letter of letters(text)) {
      page += letter.text
      for (let i = 0; i < letter.text.length; i++) places.push({ piece, from: letter.from, to: letter.to })
    }
  })

  const start = page.indexOf(wanted)
  if (start < 0) return found
  for (const { piece, from, to } of places.slice(start, start + wanted.length)) {
    found.set(piece, { from: found.get(piece)?.from ?? from, to })
  }
  return found
}

/** Every letter that is not a space, in its plain form, with its place in the text. */
function letters(text: string): { text: string; from: number; to: number }[] {
  const result = []
  let from = 0
  for (const letter of text) {
    const to = from + letter.length
    const plain = letter.normalize('NFKC').replace(/\s+/g, '').toLowerCase()
    if (plain) result.push({ text: plain, from, to })
    from = to
  }
  return result
}

/** "p.4 table 1" is page 4. Null for a web page. */
export function pageNumber(locator: string): number | null {
  const match = /^p\.(\d+)/.exec(locator)
  return match ? Number(match[1]) : null
}
