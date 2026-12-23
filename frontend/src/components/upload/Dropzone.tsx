import { useId, useRef, useState, type DragEvent } from "react"
import { UploadIcon } from "./icons"

type DropzoneProps = {
  disabled: boolean
  hasFile: boolean
  onFile: (file: File) => void
}

export function Dropzone({ disabled, hasFile, onFile }: DropzoneProps) {
  const inputId = useId()
  const inputRef = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)

  const handleDragOver = (event: DragEvent<HTMLButtonElement>) => {
    event.preventDefault()
    if (!disabled) setDragging(true)
  }

  const handleDragLeave = (event: DragEvent<HTMLButtonElement>) => {
    event.preventDefault()
    setDragging(false)
  }

  const handleDrop = (event: DragEvent<HTMLButtonElement>) => {
    event.preventDefault()
    setDragging(false)
    if (disabled) return
    const file = event.dataTransfer.files[0]
    if (file) onFile(file)
  }

  return (
    <>
      <button
        type="button"
        className={`upload-dropzone${dragging ? " upload-dropzone--active" : ""}`}
        onClick={() => inputRef.current?.click()}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        disabled={disabled}
        aria-describedby={`${inputId}-hint`}
      >
        <span className="upload-dropzone__icon" aria-hidden="true">
          <UploadIcon />
        </span>
        <span className="upload-dropzone__title">
          {hasFile ? "Choose a different file" : "Drop your resume here, or browse"}
        </span>
        <span className="upload-dropzone__hint" id={`${inputId}-hint`}>
          PDF or DOCX · up to 10 MB · one file at a time
        </span>
      </button>
      <input
        ref={inputRef}
        id={inputId}
        className="upload-sr-only"
        type="file"
        accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        tabIndex={-1}
        disabled={disabled}
        onChange={(event) => {
          const file = event.target.files?.[0]
          if (file) onFile(file)
          event.target.value = ""
        }}
      />
    </>
  )
}
