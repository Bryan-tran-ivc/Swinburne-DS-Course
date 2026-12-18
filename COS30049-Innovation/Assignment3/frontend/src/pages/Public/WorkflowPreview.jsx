// The tiles illustrate the destinations. Measured scores and counts appear inside each workspace.
function PaymentReceipt() {
  return (
    <>
      <g transform="rotate(-11 145 56)" strokeWidth="1.5">
        <rect x="56" y="20" width="145" height="72" rx="5" fill="var(--preview-shadow)" stroke="var(--preview-ink)" />
        <path d="M56 31h145v12H56z" fill="var(--preview-ink)" />
      </g>
      <g className="workflow-preview__paper">
        <path d={'M107 9h120v94' + 'l-6-4-6 4'.repeat(10) + 'z'}
          fill="var(--preview-paper)" stroke="var(--preview-ink)" />
        <path d="M121 24h40m-40 6h19m22 0h14m17-6h19m-91 16h91" className="workflow-preview__rule" />
        <rect x="118" y="46" width="97" height="15" rx="2" fill="var(--preview-tint)" />
        <path d="M125 53h23m5 0h13m25 0h15" className="workflow-preview__line" />
        <path d="M121 71h57m4 0h30m-91 7h35" className="workflow-preview__rule" />
      </g>
      <path className="workflow-preview__brackets" d="M112 46v-5h10m99 5v-5h-10m10 20v5h-10m-99-5v5h10" />
    </>
  )
}

function ReplayTrace() {
  return (
    <>
      <path d="M38 87h226" stroke="var(--preview-shadow)" />
      <g stroke="var(--preview-ink)" fill="var(--preview-paper)">
        <path d="M48 12h24v71H48c-17 0-17-71 0-71Z" fill="var(--preview-shadow)" />
        <ellipse cx="48" cy="47" rx="11" ry="35" />
        <ellipse cx="48" cy="47" rx="4" ry="12" fill="var(--preview-shadow)" />
        <path d="M65 12h199l-5 7 5 7-5 7 5 7-5 7 5 7-5 7 5 7-5 7 5 8H65c-11-12-11-59 0-71Z" />
      </g>
      <path d="M70 23h181M70 74h181" className="workflow-preview__grid" />
      <path d="M68 64h20l15-8 12 3 18-13 14 5 21-19 17 16 14-3 14 4 21-20 16 6" className="workflow-preview__trace" />
      <g className="workflow-preview__replay-cursor">
        <path d="M168 22v50" className="workflow-preview__guide" />
        <circle cx="168" cy="32" r="6" fill="var(--preview-paper)" stroke="var(--preview-ink)" strokeWidth="1.5" />
        <circle cx="168" cy="32" r="2.5" fill="var(--preview-accent)" />
      </g>
    </>
  )
}

function ModelCurves() {
  return (
    <g transform="translate(21 2) scale(.86 .93)">
      <path d="M13 7h277v82H13z" fill="var(--preview-paper)" stroke="var(--preview-grid)" transform="rotate(-3 150 48)" />
      <rect x="12" y="6" width="277" height="83" rx="2" fill="var(--preview-paper)" stroke="var(--preview-grid)" />
      <path d="M24 11v69h256" className="workflow-preview__rule" />
      <path d="M24 25h251M24 52h251M78 11v69m64-69v69m64-69v69" className="workflow-preview__grid" />
      <path d="M24 80 276 14" className="workflow-preview__guide" />
      <path d="M24 80C57 57 75 47 123 34S206 19 276 14" className="workflow-preview__rule" />
      <path d="M24 80C45 53 56 35 95 26S176 15 276 14" className="workflow-preview__line" />
      <g className="workflow-preview__difference">
        <path d="M102 24v16" className="workflow-preview__guide" />
        <circle cx="102" cy="24" r="4.5" fill="var(--preview-accent)" />
        <rect x="98" y="36" width="8" height="8" fill="var(--preview-ink)" />
      </g>
    </g>
  )
}

export default function WorkflowPreview({ scene }) {
  return (
    <svg className={'workflow-preview workflow-preview--' + scene} viewBox="0 0 300 96"
      aria-hidden="true" focusable="false" preserveAspectRatio="xMidYMid meet">
      {scene === 'check' && <PaymentReceipt />}
      {scene === 'monitor' && <ReplayTrace />}
      {scene === 'models' && <ModelCurves />}
    </svg>
  )
}
