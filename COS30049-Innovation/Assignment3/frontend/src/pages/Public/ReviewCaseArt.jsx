import { electronicsExample as payment } from './exampleTransactions.js'

const amount = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(payment.amount)

function Receipt() {
  return (
    <>
      <g transform="rotate(-7 146 77)">
        <rect x="26" y="27" width="213" height="102" rx="6" fill="#d5c5c2" stroke="#8a7976" />
        <path d="M26 49h213v14H26z" fill="#766966" />
        <rect x="43" y="87" width="23" height="16" rx="3" fill="#ebe1cd" stroke="#a1947d" />
      </g>
      <path d={'M90 15h182v115' + 'l-7-4-7 4'.repeat(13) + 'z'} fill="#fffcf9" stroke="#965565" />
      <text x="103" y="40" fontSize="15" fontWeight="650">{payment.merchant}</text>
      <text className="review-case__mono" x="103" y="58" fontSize="11">{payment.time} · Card purchase</text>
      <path d="M103 69h158" stroke="#be9c9f" strokeDasharray="3 3" />
      <text className="review-case__mono" x="103" y="101" fontSize="24">{amount}</text>
    </>
  )
}

function ReviewCutoff() {
  return (
    <>
      <rect x="25" y="23" width="270" height="102" rx="4" fill="#fffcf9" stroke="#caa8ae" />
      <path d="M45 82h228" stroke="#d8c4c7" strokeWidth="7" strokeLinecap="round" />
      <path d="M175 82h98" stroke="#9e1835" strokeWidth="7" strokeLinecap="round" />
      <path d="M175 64v36" stroke="#442c33" strokeDasharray="3 3" />
      <text x="171" y="113" textAnchor="middle" fontSize="11">Review cutoff</text>
      <path d="M232 51v27" stroke="#9e1835" />
      <circle cx="232" cy="82" r="6" fill="#fffcf9" stroke="#9e1835" strokeWidth="3" />
      <text x="232" y="45" textAnchor="middle" fontSize="13" fontWeight="650" fill="#921934">Flagged</text>
    </>
  )
}

function Charges() {
  return (
    <>
      <path d="M47 75h224" stroke="#884858" strokeWidth="2" />
      <path d="M47 96v8h224v-8" fill="none" stroke="#a37880" />
      <text x="160" y="126" textAnchor="middle" fontSize="13" fill="var(--public-ink)">Three charges in two minutes</text>
      {[47, 157, 271].map((x, i) => (
        <g key={x} transform={'translate(' + x + ' 75)'}>
          <rect x="-15" y="-15" width="30" height="30" rx="4" fill={i === 2 ? '#9e1835' : '#fffaf8'} stroke="#8d3c50" />
          <text textAnchor="middle" y="5" fill={i === 2 ? '#fffaf8' : '#602e3d'} fontWeight="650" fontSize="15">{i + 1}</text>
        </g>
      ))}
      <text x="271" y="45" textAnchor="middle" fontSize="13" fontWeight="650" fill="var(--public-red)">{payment.time}</text>
    </>
  )
}

function Decision() {
  return (
    <>
      <path d="M28 35h156v58H68l-17 16V93H28Z" fill="#fffaf8" stroke="#af8690" />
      <text x="42" y="59" fontSize="13" fontWeight="650">Cardholder report</text>
      <text x="42" y="79" fontSize="12">Unauthorized charge</text>
      <g transform="rotate(-6 218 97)">
        <rect x="137" y="77" width="154" height="40" rx="4" fill="#fff3f2" stroke="#9e1835" strokeWidth="2" />
        <path d="M146 84h137v26H146z" fill="none" stroke="#c9929b" />
        <text x="214" y="102" textAnchor="middle" fontSize="14" fontWeight="700" fill="#921934">{payment.outcome}</text>
      </g>
    </>
  )
}

const illustrations = [Receipt, ReviewCutoff, Charges, Decision]

export default function ReviewCaseArt({ step, caption }) {
  const Illustration = illustrations[step]
  return (
    <figure className="review-case" id="review-case">
      <div className="review-case__header"><span>Example case file</span><span>{payment.id}</span></div>
      <svg key={step} viewBox="0 0 320 146" aria-hidden="true" focusable="false"><Illustration /></svg>
      <figcaption>{caption}</figcaption>
    </figure>
  )
}
