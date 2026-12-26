// Draws an uploaded Word file and marks a quote in it.
import { findQuote } from './highlight'

const LOOK = `
  .docx { background: white; }
  .docx + .docx { border-top: 8px solid var(--raised); }
  .docx :is(p, span) { font-family: Calibri, Carlito, 'Helvetica Neue', Arial, sans-serif; }
  .docx td { padding: 0 5.4pt; }
  mark { color: inherit; background: var(--marker); scroll-margin: 120px; }
`

/** Gives back the first marked words, or null if the quote is not visible in the file.
 *
 * The file is drawn in a shadow root, so its styles cannot change the rest of the page.
 */
export async function drawWordSource(content: ArrayBuffer, target: HTMLElement, quote: string) {
  const { renderAsync } = await import('docx-preview')
  const paper = document.createElement('div') // not on the page until it is clean
  await renderAsync(content, paper, undefined, { inWrapper: false, renderAltChunks: false, useBase64URL: true })
  clean(paper)

  const look = document.createElement('style')
  look.textContent = LOOK
  target.attachShadow({ mode: 'open' }).append(paper, look)
  return markQuote(paper, quote)
}

/** Somebody else made this file, so nothing in it may run or load anything from the internet. */
function clean(paper: HTMLElement) {
  paper.querySelectorAll('script, iframe, object, embed, link, meta, base, form').forEach((found) => found.remove())
  for (const element of paper.querySelectorAll('*')) {
    for (const { name, value } of [...element.attributes]) {
      const isLink = element instanceof HTMLAnchorElement && name === 'href'
      const isAddress = ['href', 'xlink:href', 'src', 'srcset', 'action', 'formaction', 'poster'].includes(name)
      if (name.startsWith('on')) element.removeAttribute(name)
      else if (isLink ? !/^(https?:|mailto:)/i.test(value) : isAddress && !/^(data:image\/|#)/i.test(value)) {
        element.removeAttribute(name)
      } else if (name === 'style') element.setAttribute(name, withoutAddresses(value))
    }
    if (element instanceof HTMLAnchorElement) {
      element.target = '_blank'
      element.rel = 'noopener noreferrer'
    }
    if (element instanceof HTMLStyleElement) {
      // The list numbers start at ":root", which is called ":host" in a shadow root.
      element.textContent = withoutAddresses(element.textContent ?? '').replaceAll(':root', ':host')
    }
  }
}

/** Styles can load things too. Fonts and pictures inside the file are "data:" and may stay. */
function withoutAddresses(style: string): string {
  return style.replace(/@import[^;]*;?/gi, '').replace(/(?:url|image-set|image)\(\s*(?!["']?data:)[^)]*\)/gi, 'none')
}

function markQuote(paper: HTMLElement, quote: string): HTMLElement | null {
  const nodes: Text[] = []
  const walker = document.createTreeWalker(paper, NodeFilter.SHOW_TEXT)
  while (walker.nextNode()) {
    const node = walker.currentNode as Text
    // Words that Word hides would be marked where nobody can see it.
    if (node.parentElement?.getClientRects().length) nodes.push(node)
  }
  const pieces = nodes.map((node) => node.data)

  // The agent reads "Company | ABC Limited" in a table and "Footer: ..." at the end of the file.
  const plain = quote.replace(/^(?:header|footer|footnote|comment): /i, '').replaceAll(' | ', ' ')
  let marked = findQuote(pieces, quote)
  if (!marked.size) marked = findQuote(pieces, plain)

  let first: HTMLElement | null = null
  const pieceNumbers = [...marked.keys()]
  for (const [index, part] of marked) {
    // Between two pieces of the quote, also mark the spaces at their ends.
    const from = index === pieceNumbers[0] ? part.from : 0
    const to = index === pieceNumbers.at(-1) ? part.to : pieces[index].length
    const words = nodes[index].splitText(from)
    words.splitText(to - from)
    const mark = document.createElement('mark')
    words.replaceWith(mark)
    mark.append(words)
    first ??= mark
  }
  return first
}
