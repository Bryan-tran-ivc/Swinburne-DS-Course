/**
 * Sections of the public landing page: the example card, the count-up figures along the
 * bottom of the hero, the tool rows, the safeguards, the FAQ and the
 * closing call. Every figure here is a real project number.
 */
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import '@fontsource/instrument-serif/latin-400-italic.css'
import BrandLogo from '../../components/BrandLogo.jsx'
import Icon from '../../components/Icon.jsx'
import { illustrations } from '../../assets/illustrations/index.js'
import { useReveal } from '../../hooks/useReveal.js'
import './landing.css'

/** The hero illustration: an example card and the one note that matters, that it was flagged. */
export function FloatingCard() {
  return <div className="card-stage" role="img"
    aria-label="Example: a $486 electronics payment scored 92.6%, above its 58.2% review cutoff">
    <div className="pay-card">
      <div className="pay-card__top"><BrandLogo /></div>
      <span className="pay-card__chip" />
      <p className="pay-card__number">••••&nbsp;&nbsp;••••&nbsp;&nbsp;••••&nbsp;&nbsp;4821</p>
      <div className="pay-card__bottom">
        <div><span>Electronics</span><strong>$486.00</strong></div>
        <div className="pay-card__score"><span>Score</span><strong>92.6%</strong></div>
      </div>
    </div>
    <p className="flag-note">
      <span className="flag-note__icon"><Icon name="high" size={15} /></span>
      <span><strong>Needs review</strong>Above its 58.2% cutoff</span>
    </p>
  </div>
}

const figures = [
  { value: 6, label: 'payment portfolios' },
  { value: 47, label: 'trained models' },
  { value: 100, suffix: '%', label: 'on the Lens fact test' },
]

/** Counts a number up from 0 the first time it scrolls into view (at once with reduced motion). */
function CountUp({ value, suffix = '' }) {
  const ref = useRef(null)
  const [shown, setShown] = useState(value)
  useEffect(() => {
    const node = ref.current
    if (!node || !('IntersectionObserver' in window) || matchMedia('(prefers-reduced-motion: reduce)').matches) return undefined
    setShown(0)
    let frame = 0
    const observer = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) return
      observer.disconnect()
      const start = performance.now()
      const tick = now => {
        const t = Math.min(1, (now - start) / 1100)
        setShown(Math.round(value * (1 - (1 - t) ** 3)))   // ease-out cubic
        if (t < 1) frame = requestAnimationFrame(tick)
      }
      frame = requestAnimationFrame(tick)
    })
    observer.observe(node)
    return () => { observer.disconnect(); cancelAnimationFrame(frame) }
  }, [value])
  return <span ref={ref}>{shown}{suffix && <span className="hero-facts__suffix">{suffix}</span>}</span>
}

/** The project's numbers, as a strip along the bottom of the hero. */
export function HeroFacts() {
  return <div className="hero-facts">
    <dl className="hero-facts__figures" aria-label="FraudLens in numbers">{figures.map(item => <div key={item.label}>
      <dt>{item.label}</dt>
      {/* The real value for screen readers; the counting copy is only visual. */}
      <dd><span className="visually-hidden">{item.value}{item.suffix}</span><span aria-hidden="true"><CountUp {...item} /></span></dd>
    </div>)}</dl>
  </div>
}

const tools = [
  { to: '/check', art: 'payment', kicker: 'Score', title: 'Check one payment, or replay a stream',
    text: 'Enter the details you can see on a payment. The server builds the model features, scores it with the portfolio’s final model and saves the result.',
    points: ['Start from a recorded sample', 'Compare every model at once', 'Live replay of test-period payments'], link: 'Check a payment' },
  { to: '/queue', art: 'queue', kicker: 'Review', title: 'Work through a queue of flagged payments',
    text: 'Upload a CSV of up to 2,000 payments. Every row is checked first, then the flagged ones wait in a queue for a decision.',
    points: ['Filter by risk, status or date', 'Record confirmed fraud, cleared or escalated', 'Export any view as CSV'], link: 'Open the queue' },
  { to: '/visualization', art: 'visualization', kicker: 'Explore', title: 'See where the risk sits',
    text: 'Interactive charts of saved results: activity over time, risk by category and how close payments came to their cutoff.',
    points: ['Drag to zoom, click to filter', 'Move a cutoff and watch alerts change', 'Model results on held-out data'], link: 'Open the charts' },
  { to: '/lens', art: 'lens', kicker: 'Ask', title: 'Ask Lens about a score',
    text: 'Lens, the project’s language model, explains a saved result in plain words. Its answer is checked against the saved facts.',
    points: ['Why a payment was flagged', 'What a cutoff means', 'Banking and security questions, with sources'], link: 'Open Lens' },
]

function ToolRow({ tool, index }) {
  const ref = useReveal()
  return <article ref={ref} className={`tool-row reveal${index % 2 ? ' tool-row--flip' : ''}`}>
    <div className="tool-row__art"><img src={illustrations[tool.art]} alt="" loading="lazy" width="1120" height="560" /></div>
    <div className="tool-row__copy">
      <p className="landing-kicker">{tool.kicker}</p>
      <h3>{tool.title}</h3>
      <p>{tool.text}</p>
      <ul>{tool.points.map(point => <li key={point}><Icon name="check" size={16} />{point}</li>)}</ul>
      <Link className="link-arrow" to={tool.to}>{tool.link} <Icon name="chevronRight" size={16} /></Link>
    </div>
  </article>
}

export function ToolRows() {
  return <section className="landing-section" id="analyst-tools" tabIndex={-1} aria-labelledby="analyst-tools-title">
    <div className="landing-head">
      <p className="landing-kicker">Analyst tools</p>
      <h2 id="analyst-tools-title">Built around how a payment gets reviewed</h2>
      <p>From one score to a reviewed queue.</p>
    </div>
    <div className="tool-rows">{tools.map((tool, index) => <ToolRow key={tool.to} tool={tool} index={index} />)}</div>
  </section>
}

const safeguards = [
  { icon: 'user', title: 'A person decides', text: 'A flag asks an analyst to look. It never blocks a payment or calls it fraud.' },
  { icon: 'info', title: 'Every score explained', text: 'Each result lists the three details that moved its score the most.' },
  { icon: 'thresholds', title: 'Cutoffs from validation', text: 'Each model keeps the cutoff chosen on validation data, never on test data.' },
  { icon: 'chat', title: 'Lens checks its facts', text: 'Answers about a result are compared with the saved score, risk and factors.' },
]

export function Safeguards() {
  const ref = useReveal()
  return <section className="landing-section landing-section--tint" aria-labelledby="safeguards-title">
    <div className="landing-head">
      <p className="landing-kicker">Careful by design</p>
      <h2 id="safeguards-title">A score is a reason to look, not a verdict</h2>
    </div>
    <ul ref={ref} className="safeguards reveal">{safeguards.map((item, index) =>
      <li key={item.title} style={{ '--delay': `${index * 80}ms` }}>
        <span className="safeguards__icon"><Icon name={item.icon} size={20} /></span>
        <h3>{item.title}</h3><p>{item.text}</p>
      </li>)}</ul>
  </section>
}

const questions = [
  { q: 'Which payments can FraudLens score?',
    a: 'Card payments, online shopping, mobile money and bank account applications, across six portfolios. Each portfolio has its own inputs, models and alert cutoffs.' },
  { q: 'Where does the data come from?',
    a: 'Six public fraud datasets: three real (ULB card payments, IEEE-CIS e-commerce and Xente mobile money) and three synthetic (Sparkov, BankSim and Bank Account Fraud). Each is modelled separately, because they share no columns.' },
  { q: 'Does a high score mean the payment is fraud?',
    a: 'No. It means the score reached the cutoff that model uses to ask for a review. An analyst looks at the evidence and records the decision.' },
  { q: 'What is Lens?',
    a: 'Lens is the built-in AI assistant, a language model (GPT-2 XL) fine-tuned for FraudLens. It explains a saved result in plain words and answers general banking and security questions, citing the passages it used.' },
  { q: 'Can I try it without an account?',
    a: 'Yes. The score simulator on this page works without signing in. The workspace needs an account from your team administrator.' },
]

export function Faq() {
  return <section className="landing-section" id="faq" tabIndex={-1} aria-labelledby="faq-title">
    <div className="landing-head">
      <p className="landing-kicker">Questions</p>
      <h2 id="faq-title">What people ask first</h2>
    </div>
    <div className="faq-list">{questions.map(item => <details key={item.q} className="faq-item">
      <summary>{item.q}<span className="faq-item__chev" aria-hidden="true"><Icon name="chevronDown" size={16} /></span></summary>
      <p>{item.a}</p>
    </details>)}</div>
  </section>
}

export function ClosingCall() {
  return <section className="closing-call fraudlens-hero" aria-labelledby="closing-title">
    <h2 id="closing-title">Ready to look closer at a payment?</h2>
    <p>Open the workspace to score a payment, review the queue and ask Lens about a result.</p>
    <div className="closing-call__actions">
      <Link className="btn btn--primary" to="/overview">Open workspace</Link>
      <Link className="btn btn--secondary" to="/about">About the project</Link>
    </div>
  </section>
}
