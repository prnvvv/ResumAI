// Handoff for a resume dropped on the landing page before the upload route mounts.
let pendingFile: File | null = null

export function setPendingResumeFile(file: File): void {
  pendingFile = file
}

export function takePendingResumeFile(): File | null {
  const file = pendingFile
  pendingFile = null
  return file
}
