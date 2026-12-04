/** The Undercut mark: the red arrow comes out ahead under the white bar. Same drawing as `app/icon.svg`
 * (keep them in step); plain SVG with literal colours so the OG image route can render it too. */
export function LogoMark({ size = 32, className }: { size?: number; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" className={className} aria-hidden>
      <rect width="32" height="32" rx="7" fill="#111317" />
      <g transform="translate(3.4 0) skewX(-12)">
        <rect x="6" y="7" width="13" height="5" fill="#f2f3f5" />
        <path d="M6 16h14v-4l7 7-7 7v-4H6z" fill="#ff2d2d" />
      </g>
    </svg>
  );
}
