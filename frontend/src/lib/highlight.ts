/** Which pieces of text on a page make up the quote. Empty if it is not there.
 *
 * A PDF stores a line as several pieces, so spaces are ignored on both sides.
 */
export function findQuote(pieces: string[], quote: string): Set<number> {
  const wanted = squeeze(quote)
  const found = new Set<number>()
  if (!wanted) return found

  const starts: number[] = []
  let page = ''
  for (const piece of pieces) {
    starts.push(page.length)
    page += squeeze(piece)
  }

  const from = page.indexOf(wanted)
  if (from < 0) return found
  const to = from + wanted.length
  pieces.forEach((piece, index) => {
    const start = starts[index]
    const end = start + squeeze(piece).length
    if (end > start && start < to && end > from) found.add(index)
  })
  return found
}

function squeeze(text: string): string {
  return text.normalize('NFKC').replace(/\s+/g, '').toLowerCase()
}

/** "p.4 table 1" is page 4. Null for a web page. */
export function pageNumber(locator: string): number | null {
  const match = /^p\.(\d+)/.exec(locator)
  return match ? Number(match[1]) : null
}
