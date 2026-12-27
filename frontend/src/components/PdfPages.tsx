import { useState } from 'react'
import { Document, Page } from '@/lib/pdf'
import Working from './Working'

/** Every page of a PDF, one under the other. */
export default function PdfPages({ url, width }: { url: string; width: number }) {
  const [pages, setPages] = useState(0)
  return (
    <Document
      file={url}
      onLoadSuccess={({ numPages }) => setPages(numPages)}
      loading={<Working>Opening the file…</Working>}
      error={<p className="hint">This file could not be opened. Download it instead.</p>}
    >
      {Array.from({ length: pages }, (_, index) => (
        <Page key={index} pageNumber={index + 1} width={width} renderAnnotationLayer={false} renderTextLayer={false} />
      ))}
    </Document>
  )
}
