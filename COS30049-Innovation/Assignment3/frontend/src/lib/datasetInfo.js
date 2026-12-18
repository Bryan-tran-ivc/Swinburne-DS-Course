/**
 * datasetInfo.js - plain-language facts about the datasets and models that the
 * catalog (GET /api/datasets) does not carry as text, plus helpers that group and
 * order catalog entries for pickers.
 *
 * Why here: the same wording is needed by the Check page (pickers) and the Models
 * page (facts, table), so it lives in one place. Numbers are NEVER stored here; they
 * always come from the catalog so they cannot drift from the server.
 */

/**
 * The product lines an analyst works in, in display order. Each dataset is shown as one
 * portfolio inside one of them, under a product name instead of its research name. The
 * server keeps the research names; `api/datasets.js` and `api/predictions.js` swap them.
 */
export const PRODUCT_LINES = [
  { id: 'cards', title: 'Cards' },
  { id: 'payments', title: 'Online and mobile payments' },
  { id: 'banking', title: 'Banking' },
]

/** Provider examples illustrate the product type. Fraud rates come from the dataset catalog. */
export const PORTFOLIOS = {
  ulb: {
    line: 'cards', name: 'Credit cards · Europe',
    description: 'Card payments by European cardholders. Card details arrive masked, as transformed signals.',
    exampleProvider: { name: 'Santander', logo: 'santander.png' },
  },
  sparkov: {
    line: 'cards', name: 'Credit cards · United States',
    description: 'Card payments by US cardholders, with merchant, category and location.',
    exampleProvider: { name: 'Chase', logo: 'chase.png' },
  },
  ieee_cis: {
    line: 'payments', name: 'Online checkout',
    description: 'Card-not-present e-commerce payments with device, identity and address signals.',
    exampleProvider: { name: 'PayPal', logo: 'paypal.svg' },
  },
  xente: {
    line: 'payments', name: 'Mobile wallet',
    description: 'Mobile wallet payments for airtime, utility bills and transfers in Ugandan shillings (UGX).',
    exampleProvider: { name: 'Airtel Money', logo: 'airtel.png' },
  },
  banksim: {
    line: 'banking', name: 'Debit payments',
    description: 'Payments from customer bank accounts to merchants, in EUR.',
    exampleProvider: { name: 'BBVA', logo: 'bbva.png' },
  },
  baf: {
    line: 'banking', name: 'Account opening',
    description: 'New bank-account applications screened for application fraud.',
    exampleProvider: { name: 'Monzo', logo: 'monzo.png' },
  },
}

/** One-line description of each dataset, shown under its name in the pickers. */
export const DATASET_DESCRIPTIONS = Object.fromEntries(Object.entries(PORTFOLIOS).map(([key, p]) => [key, p.description]))

/**
 * The product name of a dataset, or the server's name for a dataset added later.
 * @param {string} key - dataset key
 * @param {string} [fallback] - the name the server sent
 * @returns {string}
 */
export function portfolioName(key, fallback) {
  return PORTFOLIOS[key] ? PORTFOLIOS[key].name : fallback || key
}

/** Words for the model families. */
export const FAMILY_LABELS = {
  classification: 'Classification',
  clustering: 'Clustering',
  anomaly: 'Anomaly detection',
  regression: 'Regression',
}

/** Display order of the families in pickers and charts. */
export const FAMILY_ORDER = ['classification', 'clustering', 'anomaly', 'regression']

/** Learning type for each family (supervised models were trained with the fraud label). */
export const LEARNING_TYPES = {
  classification: 'Supervised',
  clustering: 'Unsupervised',
  anomaly: 'Unsupervised',
  regression: 'Supervised (amount)',
}

/** Words for how a dataset takes its input. */
export const INPUT_MODE_LABELS = {
  form: 'Form: type the payment values',
  sample: 'Sample only: pick a stored payment',
}

/**
 * Group a catalog list by product line, in PRODUCT_LINES order and then catalog order.
 * A dataset with no known line goes into a last "Other" group, so nothing is ever hidden.
 * @param {object[]} datasets - the `datasets` array from GET /api/datasets
 * @returns {Array<{id: string, title: string, items: object[]}>} only non-empty groups
 */
export function groupDatasets(datasets) {
  const lineOf = (d) => (PORTFOLIOS[d.key] ? PORTFOLIOS[d.key].line : 'other')
  return [...PRODUCT_LINES, { id: 'other', title: 'Other' }]
    .map((line) => ({ ...line, items: datasets.filter((d) => lineOf(d) === line.id) }))
    .filter((group) => group.items.length > 0)
}

/**
 * Models that can score a payment: the regressor predicts an amount, not a risk, so it
 * is hidden from every model picker.
 * @param {object|undefined} dataset - one catalog dataset
 * @returns {object[]}
 */
export function scoringModels(dataset) {
  return (dataset ? dataset.models : []).filter((m) => m.key !== 'expected_amount' && m.family !== 'regression')
}

/**
 * Group scoring models by family for a picker: families in a fixed order, and the
 * final model first inside its family.
 * @param {object|undefined} dataset - one catalog dataset
 * @returns {Array<{family: string, label: string, models: object[]}>}
 */
export function modelsByFamily(dataset) {
  const models = scoringModels(dataset)
  return FAMILY_ORDER.map((family) => ({
    family,
    label: FAMILY_LABELS[family],
    models: models.filter((m) => m.family === family).sort((a, b) => Number(b.is_final) - Number(a.is_final)),
  })).filter((group) => group.models.length > 0)
}

/**
 * The label of the entity ID box, from the schema's `entity_label` ("account" -> "Account ID").
 * @param {string|null|undefined} entityLabel
 * @returns {string}
 */
export function entityIdLabel(entityLabel) {
  if (!entityLabel) return 'Entity ID'
  return `${entityLabel.charAt(0).toUpperCase()}${entityLabel.slice(1)} ID`
}
