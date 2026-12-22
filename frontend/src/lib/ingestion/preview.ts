const ALLOWED_TAGS = new Set([
  "P",
  "DIV",
  "SPAN",
  "H1",
  "H2",
  "H3",
  "H4",
  "H5",
  "H6",
  "UL",
  "OL",
  "LI",
  "TABLE",
  "THEAD",
  "TBODY",
  "TFOOT",
  "TR",
  "TD",
  "TH",
  "STRONG",
  "B",
  "EM",
  "I",
  "U",
  "BR",
  "HR",
  "BLOCKQUOTE",
  "PRE",
  "CODE",
])

const DROP_WITH_CONTENT = new Set(["SCRIPT", "STYLE", "IFRAME", "OBJECT", "EMBED", "TEMPLATE", "SVG", "MATH"])

/**
 * Converts a DOCX file into sanitized HTML for an in-browser preview.
 * Only text and basic document structure survive; all attributes, links,
 * images, styles, scripts, and embedded objects are discarded so untrusted
 * document content can never execute or fetch resources.
 */
export async function renderDocxPreview(file: File): Promise<string> {
  const mammoth = await import("mammoth")
  const arrayBuffer = await file.arrayBuffer()
  const result = await mammoth.convertToHtml({ arrayBuffer })
  return sanitizePreviewHtml(result.value)
}

function sanitizePreviewHtml(html: string): string {
  const parser = new DOMParser()
  const parsed = parser.parseFromString(html, "text/html")
  const output = document.createElement("div")

  const copyNode = (node: Node, parent: HTMLElement) => {
    if (node.nodeType === Node.TEXT_NODE) {
      const text = node.textContent ?? ""
      if (text) parent.appendChild(document.createTextNode(text))
      return
    }
    if (node.nodeType !== Node.ELEMENT_NODE) return
    const element = node as Element
    const tag = element.tagName.toUpperCase()
    if (DROP_WITH_CONTENT.has(tag)) return

    if (!ALLOWED_TAGS.has(tag)) {
      for (const child of Array.from(element.childNodes)) copyNode(child, parent)
      return
    }

    const clean = document.createElement(tag.toLowerCase())
    for (const child of Array.from(element.childNodes)) copyNode(child, clean)
    parent.appendChild(clean)
  }

  for (const child of Array.from(parsed.body.childNodes)) copyNode(child, output)
  return output.innerHTML
}
