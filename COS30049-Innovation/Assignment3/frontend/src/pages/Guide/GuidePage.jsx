import { Link } from 'react-router-dom'
import Icon from '../../components/Icon.jsx'
import PageHeader from '../../components/PageHeader.jsx'
import './guide.css'

const tasks = [
  { icon: 'check_payment', to: '/check', title: 'Check a payment', description: 'Choose a sample for your first check, enter a payment or start a live replay.' },
  { icon: 'queue', to: '/queue?status=new&flagged=true', title: 'Review new flags', description: 'Inspect flagged results and record a decision.' },
  { icon: 'upload', to: '/queue?upload=1', title: 'Check a CSV file', description: 'Score a batch from one portfolio and open its results.' },
  { icon: 'overview', to: '/visualization', title: 'Explore payment charts', description: 'Compare activity, risk and patterns by category.' },
  { icon: 'chat', to: '/lens', title: 'Ask Lens AI', description: 'Ask about a score or the factors behind a saved result.' },
  { icon: 'thresholds', to: '/thresholds?view=capacity', title: 'Plan review capacity', description: 'Explore how a cutoff affects alerts and missed cases.' },
]

const questions = [
  ['What does a flag mean?', 'The score reached the model’s review threshold. Use the result, its contributing factors and any available payment history to decide whether to clear it or investigate further.'],
  ['Which portfolio should I choose?', 'Choose the dataset that matches the payment you want to check. Each portfolio has its own fields, models and thresholds. For a first walkthrough, use a stored sample so the fields are filled in for you.'],
  ['What am I seeing in the live monitor?', 'Select Live monitor inside Check a payment to replay recorded payments in order. Open CSV upload & queue to review the saved results.'],
  ['Does the threshold explorer change future results?', 'The explorer shows how a different threshold would have affected the validation data. The scoring service continues using the threshold saved with the model.'],
]

export default function GuidePage() {
  return (
    <div className="page guide-page">
      <PageHeader title="Analyst guide" description="Find a starting point or look up what a result means." />
      <section className="guide-directory" aria-labelledby="guide-start">
        <h2 id="guide-start">Common tasks</h2>
        <div className="guide-tasks">
          {tasks.map(({ icon, to, title, description }) => (
            <Link className="guide-task" to={to} key={title}>
              <span className="guide-task__icon"><Icon name={icon} size={23} /></span>
              <span className="guide-task__copy"><strong>{title}</strong><span>{description}</span></span>
              <Icon name="chevronRight" size={17} />
            </Link>
          ))}
        </div>
      </section>
      <section className="guide-questions" aria-labelledby="guide-questions">
        <h2 id="guide-questions">Understanding the workspace</h2>
        {questions.map(([question, answer]) => (
          <details key={question}>
            <summary>{question}<Icon name="chevronDown" size={18} /></summary>
            <p>{answer}</p>
          </details>
        ))}
      </section>
    </div>
  )
}
