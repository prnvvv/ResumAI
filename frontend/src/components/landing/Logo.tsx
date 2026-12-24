type LogoProps = {
  /** Width of the icon in px. The icon is 22x25 at its default size. */
  size?: number
  /** Colour of the pencil cut-out; defaults to the current page theme background. */
  cutoutColor?: string
}

/** The 22x25 white document-and-pencil mark used in the header and footer. */
export default function Logo({ size = 22, cutoutColor = "var(--blue, #2251d6)" }: LogoProps) {
  const height = Math.round((size * 25) / 22)
  return (
    <svg
      width={size}
      height={height}
      viewBox="0 0 22 25"
      fill="none"
      aria-hidden="true"
      focusable="false"
    >
      <path
        d="M3.4 1.1h9l6.4 6.4v14.1a2.3 2.3 0 0 1-2.3 2.3H3.4a2.3 2.3 0 0 1-2.3-2.3V3.4a2.3 2.3 0 0 1 2.3-2.3Z"
        fill="#fff"
      />
      <path
        d="M12.4 1.1v6.4h6.4"
        stroke={cutoutColor}
        strokeWidth="1.4"
        strokeLinejoin="round"
      />
      <path
        d="m5.7 17.9.95-3.35L13.9 7.3l2.4 2.4-7.25 7.25-3.35.95Z"
        fill={cutoutColor}
      />
      <path d="m13.2 8 2.4 2.4" stroke="#fff" strokeWidth="1.1" />
    </svg>
  )
}
