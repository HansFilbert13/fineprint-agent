const LETTERS: Record<string, string> = {
  pdf: 'PDF',
  docx: 'DOC',
  xlsx: 'XLS',
  xlsm: 'XLS',
  csv: 'CSV',
  txt: 'TXT',
  pptx: 'PPT',
}

/** A page with the type of file on it. The name beside it says the same, so screen readers skip it. */
export default function FileIcon({ name }: { name: string }) {
  const ending = name.split('.').pop()?.toLowerCase() ?? ''
  return (
    <svg className="file-icon" viewBox="0 0 24 30" width="29" height="36" aria-hidden="true">
      <path d="M3 1h12l8 8v18a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V3a2 2 0 0 1 2-2z" />
      <path d="M15 1v8h8" />
      <text x="12" y="22">
        {LETTERS[ending]}
      </text>
    </svg>
  )
}
