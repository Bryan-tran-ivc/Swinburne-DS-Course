const stages = [
  { title: 'Choose a payment', detail: 'Start with a recorded example or enter the details supported by the portfolio.' },
  { title: 'Read the score', detail: 'The selected model flags a payment when its score reaches the model’s review threshold.' },
  { title: 'Record a decision', detail: 'An analyst checks the evidence, records a decision and can leave a note for the next reviewer.' },
]

/** Explain the three steps from an input record to a human review. */
export default function AboutProcess() {
  return <section className="about-method" aria-labelledby="method-title">
    <h2 id="method-title">How a payment reaches an analyst</h2>
    <ol>{stages.map(stage => <li key={stage.title}><h3>{stage.title}</h3><p>{stage.detail}</p></li>)}</ol>
  </section>
}
