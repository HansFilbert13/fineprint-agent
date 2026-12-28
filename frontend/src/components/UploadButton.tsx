type Props = {
  children: string
  isDisabled?: boolean
  onFiles: (files: File[]) => void
}

export default function UploadButton({ children, isDisabled, onFiles }: Props) {
  return (
    <label className="button">
      {children}
      <input
        type="file"
        multiple
        disabled={isDisabled}
        accept=".pdf,.docx,.xlsx,.xlsm,.csv,.txt"
        onChange={(event) => {
          const files = [...(event.target.files ?? [])]
          event.target.value = '' // so the same file can be chosen again
          if (files.length) onFiles(files)
        }}
      />
    </label>
  )
}
