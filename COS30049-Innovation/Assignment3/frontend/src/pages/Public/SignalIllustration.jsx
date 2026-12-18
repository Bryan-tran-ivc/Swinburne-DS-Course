const scenes = {
  device: (
    <>
      <rect x="6" y="5" width="29" height="20" rx="2.5" fill="var(--demo-paper)" />
      <path d="M6 21h29M20 25v5m-7 1h14" />
      <rect x="28" y="14" width="13" height="19" rx="2.5" fill="var(--demo-wash)" />
      <path d="M32 18h5m-3 11h1" />
    </>
  ),
  abroad: (
    <>
      <circle cx="20" cy="19" r="13" fill="var(--demo-paper)" />
      <ellipse cx="20" cy="19" rx="6" ry="13" />
      <path d="M7 19h26m-23-8c5 4 13 4 19 0m-19 16c5-4 13-4 19 0" />
      <path d="M29 12a6 6 0 1 1 12 0c0 4-6 10-6 10s-6-6-6-10Z" fill="var(--demo-wash)" stroke="var(--demo-accent)" />
      <circle cx="35" cy="12" r="1.7" fill="var(--demo-accent)" stroke="none" />
    </>
  ),
  night: (
    <>
      <path d="M9 29V9a3 3 0 0 1 3-3h23a3 3 0 0 1 3 3v20Z" fill="var(--demo-paper)" />
      <path d="M15 29V10m-6 9h6M6 30h35" />
      <path d="M27 10a7 7 0 1 0 7 10 8 8 0 0 1-7-10Z" fill="var(--demo-wash)" stroke="var(--demo-accent)" />
      <path d="M32 10v4m-2-2h4" />
    </>
  ),
  payee: (
    <>
      <g transform="rotate(-6 22 19)">
        <rect x="6" y="7" width="32" height="22" rx="2" fill="var(--demo-paper)" />
        <circle cx="15" cy="15" r="3.1" fill="var(--demo-wash)" />
        <path d="M10 23c1-6 9-6 10 0m3-10h9m-9 5h6" />
      </g>
      <circle cx="36" cy="26" r="6.5" fill="var(--demo-wash)" stroke="var(--demo-accent)" />
      <path d="M33 26h6m-3-3v6" stroke="var(--demo-accent)" />
    </>
  ),
}

export default function SignalIllustration({ signal }) {
  return (
    <svg className="signal-illustration" viewBox="0 0 48 38" aria-hidden="true" focusable="false"
      fill="none" stroke="currentColor" strokeWidth="1.55" strokeLinecap="round" strokeLinejoin="round">
      <ellipse cx="24" cy="32" rx="18" ry="2.1" fill="var(--demo-shadow)" stroke="none" />
      {scenes[signal]}
    </svg>
  )
}
