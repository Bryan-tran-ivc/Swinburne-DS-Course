import { useState } from 'react'
import { Link } from 'react-router-dom'
import BrandLogo from '../../components/BrandLogo.jsx'
import { PORTFOLIOS, PRODUCT_LINES } from '../../lib/datasetInfo.js'
import TeamRoster from '../Team/TeamRoster.jsx'
import AboutProcess from './AboutProcess.jsx'
import { ClosingCall, Faq, FloatingCard, HeroFacts, Safeguards, ToolRows } from './LandingSections.jsx'
import PublicFrame from './PublicFrame.jsx'
import ScoreDemo from './ScoreDemo.jsx'

/** Glide down to the simulator instead of jumping (a plain jump with reduced motion). */
function scrollToTry(event) {
  const target = document.getElementById('try')
  if (!target) return
  event.preventDefault()
  const smooth = !window.matchMedia('(prefers-reduced-motion: reduce)').matches
  target.scrollIntoView({ behavior: smooth ? 'smooth' : 'auto', block: 'start' })
  target.focus({ preventScroll: true })   // keyboard and screen-reader users continue from the section
  window.history.replaceState(window.history.state, '', '#try')
}

export function LandingPage() {
  return <PublicFrame title="Payment risk, in focus">
    <section className="landing-hero" aria-labelledby="cover-title">
      <div className="landing-hero__copy">
        <div className="landing-hero__brand"><BrandLogo /></div>
        <p className="landing-hero__eyebrow">For fraud analysts at banks and payment providers</p>
        <h1 id="cover-title">Payment risk, <em>in focus.</em></h1>
        <p className="landing-hero__intro">FraudLens scores each payment, shows which details moved the score, and leaves the decision to an analyst.</p>
        <p className="landing-hero__more">Check a single payment or a CSV of up to 2,000, compare every model on the same payment, and ask Lens, the built-in assistant, to explain a result in plain words.</p>
        <div className="landing-hero__actions">
          <Link className="btn btn--primary" to="/overview">Open workspace</Link>
          <a className="btn btn--secondary" href="#try" onClick={scrollToTry}>Try a score</a>
        </div>
        <p className="landing-hero__note">No account needed to try a score on this page.</p>
      </div>
      <FloatingCard />
      <HeroFacts />
    </section>

    <section className="public-lab landing-simulator" id="try" tabIndex={-1} aria-labelledby="try-title">
      <div className="landing-head">
        <p className="landing-kicker">Try it</p>
        <h2 id="try-title">See how a score responds</h2>
        <p>Move the amount and switch details on or off. The score and its reasons update as you go.</p>
      </div>
      <ScoreDemo />
    </section>
    <ToolRows />
    <Safeguards />
    <Faq />
    <ClosingCall />
  </PublicFrame>
}

const researchNames = { ulb: 'ULB', sparkov: 'Sparkov', ieee_cis: 'IEEE-CIS', xente: 'Xente', banksim: 'BankSim', baf: 'BAF' }

export function AboutPage() {
  const [line, setLine] = useState('all')
  const portfolios = Object.entries(PORTFOLIOS).filter(([, value]) => line === 'all' || value.line === line)
  return <PublicFrame title="About the project">
    <section className="about-intro fraudlens-hero" aria-labelledby="about-title"><div className="about-intro__inner">
      <div><p className="editorial-label">About FraudLens</p><h1 id="about-title">From payment data to human review.</h1></div>
      <div><p>FraudLens helps bank analysts investigate payments across six research portfolios. Each model scores a payment against its own cutoff. An analyst reviews the evidence and records the decision.</p>
        <a className="btn btn--secondary" href="#team">Meet the team</a></div>
    </div></section>
    <section className="public-tool-section" id="team" tabIndex={-1}>
      <div className="public-section-title"><h2>The project team</h2><p>COS30049 · Computing Technology Innovation Project</p></div>
      <TeamRoster />
    </section>
    <section className="public-lab" aria-labelledby="portfolios-title">
      <div className="public-section-title"><h2 id="portfolios-title">The research portfolios</h2><p>Each dataset has its own inputs, models and alert thresholds.</p></div>
      <div className="portfolio-filters" aria-label="Filter portfolios" role="group">
        {[{ id: 'all', title: 'All portfolios' }, ...PRODUCT_LINES].map(item =>
          <button type="button" key={item.id} aria-pressed={line === item.id} onClick={() => setLine(item.id)}>{item.title}</button>
        )}
      </div>
      <div className="portfolio-index">{portfolios.map(([key, data]) => <article key={key}>
        <span className="portfolio-code">{researchNames[key]}</span><div><h3>{data.name}</h3><p>{data.description}</p></div>
        <Link aria-label={`Open models for ${data.name}`} to={`/models?dataset=${key}`}>View models</Link>
      </article>)}</div>
    </section>
    <AboutProcess />
  </PublicFrame>
}
