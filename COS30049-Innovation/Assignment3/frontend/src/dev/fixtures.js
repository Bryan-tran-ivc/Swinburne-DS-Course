/**
 * fixtures.js - sample data for the development style guide ONLY.
 *
 * Rules:
 *  - Only src/dev/StyleGuide.jsx imports this file. Production code must never import
 *    it (there is no mock API layer in this project; pages talk to the real back end).
 *  - Shapes follow the API responses (schema field) and
 *    section 7 (Prediction, compare, analytics, thresholds, errors), so the style guide
 *    shows components with data that looks like the real responses.
 *  - Numbers the API examples do not give (histogram bins, curve points) are invented and
 *    only meant to give the charts something to draw.
 */

/** Input schema fields in the schema endpoint's shape (Xente dataset). */
export const fixtureSchemaFields = [
  { name: 'amount', label: 'Amount', type: 'number', group: 'main', required: true, min: -1000000, max: 9880000, unit: 'UGX', options: null, default: 1000, help: 'Size of the payment. Negative means money into the account.' },
  { name: 'hour', label: 'Hour of day', type: 'number', group: 'main', required: true, min: 0, max: 24, unit: 'h', options: null, default: 14, help: 'Hour from 0 to 24.' },
  { name: 'weekday', label: 'Weekday', type: 'integer', group: 'main', required: true, min: 0, max: 6, unit: null, options: null, default: 2, help: 'Monday is 0.' },
  { name: 'ProviderId', label: 'Provider', type: 'category', group: 'main', required: true, min: null, max: null, unit: null, options: ['ProviderId_1', 'ProviderId_3', 'ProviderId_4', 'ProviderId_5'], default: 'ProviderId_3', help: 'Who handled the payment.' },
  { name: 'ProductId', label: 'Product', type: 'category', group: 'main', required: true, min: null, max: null, unit: null, options: ['ProductId_3', 'ProductId_10', 'ProductId_15'], default: 'ProductId_15', help: null },
  { name: 'ProductCategory', label: 'Product category', type: 'category', group: 'main', required: true, min: null, max: null, unit: null, options: ['airtime', 'financial_services', 'utility_bill'], default: 'financial_services', help: null },
  { name: 'ChannelId', label: 'Channel', type: 'category', group: 'main', required: true, min: null, max: null, unit: null, options: ['ChannelId_1', 'ChannelId_2', 'ChannelId_3'], default: 'ChannelId_3', help: null },
  { name: 'PricingStrategy', label: 'Pricing strategy', type: 'category', group: 'main', required: false, min: null, max: null, unit: null, options: ['0', '1', '2', '4'], default: '2', help: 'Optional.' },
  { name: 'acct_prev_mean_amt', label: 'Previous mean amount', type: 'number', group: 'history', required: false, min: 0, max: 5000000, unit: 'UGX', options: null, default: null, help: 'Average of the account’s earlier payments.' },
  { name: 'acct_secs_since_prev', label: 'Seconds since previous payment', type: 'number', group: 'history', required: false, min: 0, max: 8000000, unit: 's', options: null, default: null, help: null },
  { name: 'acct_count_1D', label: 'Payments in the last day', type: 'integer', group: 'history', required: false, min: 0, max: 200, unit: null, options: null, default: 0, help: null },
  { name: 'acct_amt_sum_1D', label: 'Amount in the last day', type: 'number', group: 'history', required: false, min: 0, max: 9000000, unit: 'UGX', options: null, default: 0, help: null },
  { name: 'value', label: 'Value', type: 'number', group: 'advanced', required: false, min: 0, max: 9880000, unit: 'UGX', options: null, default: null, help: 'Defaults to the absolute amount.' },
  { name: 'demo_flag', label: 'Demo checkbox (style guide only)', type: 'boolean', group: 'advanced', required: false, min: null, max: null, unit: null, options: null, default: false, help: 'Shows how a boolean field is drawn.' },
]

/** A 422 `fields` list, as in the API's 422 error. */
export const fixtureServerFieldErrors = [
  { field: 'amount', message: 'Enter an amount above 0.' },
  { field: 'acct_prev_mean_amt', message: 'Previous mean amount cannot be negative.' },
]

/** A Prediction object in the API's shape. */
export const fixturePrediction = {
  id: 17,
  created_at: '2026-11-12T08:15:30Z',
  source: 'form',
  dataset: 'xente',
  dataset_name: 'Xente mobile money',
  model: { key: 'tuned_random_forest', name: 'Tuned Random Forest', family: 'classification', is_final: true },
  score: 0.91,
  score_kind: 'probability',
  threshold: 0.5824,
  high_threshold: 0.7912,
  score_ratio: 1.56,
  flagged: true,
  risk_level: 'high',
  factors: [{ field: 'amount', label: 'Amount', direction: 'raised', delta: 0.62 }],
  explanation: { text: 'High risk: ...', source: 'template' },
  extras: {
    expected_amount: { expected: 1200.0, actual: 500000.0, ratio: 416.7, currency: 'UGX' },
    cluster: { group: 2, distance: 51.2, threshold: 42.8, flagged: true },
  },
  inputs: { amount: 500000, hour: 14 },
  warnings: [{ field: 'amount', message: 'Larger than any training payment.' }],
  history_source: 'none',
  entity_id: 'ACC-1042',
  base_sample_id: null,
  actual_label: null,
  batch_id: null,
  review: { status: 'new', note: '', reviewed_at: null },
  latency_ms: 41,
}

/** Rows for the DataTable: the Prediction above plus two made-up neighbours. */
export const fixtureQueueRows = [
  fixturePrediction,
  { ...fixturePrediction, id: 18, score: 0.66, score_ratio: 1.13, risk_level: 'medium', entity_id: 'ACC-2231', review: { status: 'escalated', note: '', reviewed_at: null } },
  { ...fixturePrediction, id: 19, score: 0.08, score_ratio: 0.14, risk_level: 'low', flagged: false, entity_id: 'ACC-0007', review: { status: 'cleared', note: '', reviewed_at: null } },
]

/** Compare-all-models response, extended with extra models for the chart. */
export const fixtureCompare = {
  dataset: 'xente',
  results: [
    { model: { key: 'xgboost', name: 'XGBoost', family: 'classification', is_final: false }, score: 0.44, score_kind: 'probability', threshold: 0.0131, score_ratio: 33.6, flagged: true, risk_level: 'medium' },
    { model: { key: 'tuned_random_forest', name: 'Tuned Random Forest', family: 'classification', is_final: true }, score: 0.91, score_kind: 'probability', threshold: 0.5824, score_ratio: 1.56, flagged: true, risk_level: 'high' },
    { model: { key: 'logistic_regression', name: 'Logistic Regression', family: 'classification', is_final: false }, score: 0.2, score_kind: 'probability', threshold: 0.4, score_ratio: 0.5, flagged: false, risk_level: 'low' },
  ],
  extras: {},
  warnings: [],
  latency_ms: 180,
}

/** Analytics overview response, filled with a few made-up points. */
export const fixtureOverview = {
  kpis: { scored: 132, flagged: 17, flag_rate: 0.129, unreviewed_high: 4, median_latency_ms: 38 },
  timeseries: [
    { t: '2026-11-12T08:15:00Z', scored: 4, flagged: 1 },
    { t: '2026-11-12T08:16:00Z', scored: 7, flagged: 0 },
    { t: '2026-11-12T08:17:00Z', scored: 5, flagged: 2 },
    { t: '2026-11-12T08:18:00Z', scored: 9, flagged: 1 },
    { t: '2026-11-12T08:19:00Z', scored: 6, flagged: 3 },
  ],
  by_category: {
    field: 'ProductCategory',
    items: [
      { value: 'airtime', scored: 10, flagged: 1 },
      { value: 'financial_services', scored: 25, flagged: 9 },
      { value: 'utility_bill', scored: 12, flagged: 2 },
    ],
  },
  scatter: [
    { id: 17, amount: 500000, score_ratio: 1.56, risk_level: 'high' },
    { id: 18, amount: 120000, score_ratio: 1.13, risk_level: 'medium' },
    { id: 19, amount: 900, score_ratio: 0.14, risk_level: 'low' },
    { id: 20, amount: 4500, score_ratio: 0.3, risk_level: 'low' },
    { id: 21, amount: 2000000, score_ratio: 1.9, risk_level: 'high' },
    { id: 22, amount: 60000, score_ratio: 0.9, risk_level: 'low' },
  ],
  score_histogram: { bin_edges: [0, 0.2, 0.4, 0.6, 0.8, 1], counts: [70, 31, 14, 9, 8] },
  by_risk_level: { low: 101, medium: 14, high: 17 },
}

/** Model metrics (API shape) for two datasets, used by the bar chart and heat map. */
export const fixtureModelMetrics = {
  dataset: 'xente',
  models: [
    { key: 'logistic_regression', name: 'Logistic Regression', family: 'classification', is_final: false, threshold: 0.4, validation: { precision: 0.31, recall: 0.62, f1: 0.41, pr_auc: 0.38 }, test: { precision: 0.29, recall: 0.6, f1: 0.39, pr_auc: 0.35 } },
    { key: 'xgboost', name: 'XGBoost', family: 'classification', is_final: false, threshold: 0.0131, validation: { precision: 0.78, recall: 0.81, f1: 0.79, pr_auc: 0.84 }, test: { precision: 0.74, recall: 0.8, f1: 0.77, pr_auc: 0.82 } },
    { key: 'tuned_random_forest', name: 'Tuned Random Forest', family: 'classification', is_final: true, threshold: 0.5824, validation: { precision: 0.86, recall: 0.83, f1: 0.84, pr_auc: 0.89 }, test: { precision: 0.83, recall: 0.82, f1: 0.82, pr_auc: 0.87 } },
  ],
}

/** F1 by dataset (rows) and model (columns); null marks a model that dataset does not have. */
export const fixtureF1Matrix = {
  datasets: ['ULB', 'Xente', 'Sparkov'],
  models: ['Logistic Regression', 'Random Forest', 'XGBoost', 'LightGBM'],
  z: [
    [0.72, 0.81, 0.84, 0.83],
    [0.41, 0.8, 0.79, 0.77],
    [0.35, 0.7, 0.78, null],
  ],
}

/** Threshold explorer response; curve and histogram values are invented. */
export const fixtureThresholds = {
  dataset: 'xente',
  model: 'tuned_random_forest',
  default_threshold: 0.5824,
  threshold: 0.4,
  curve: {
    thresholds: [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9],
    precision: [0.1, 0.2, 0.4, 0.55, 0.7, 0.82, 0.9, 0.95, 0.98],
    recall: [0.99, 0.97, 0.93, 0.9, 0.86, 0.8, 0.7, 0.5, 0.2],
    alerts: [900, 600, 400, 300, 200, 150, 90, 50, 20],
  },
  histogram: {
    bin_edges: [0, 0.2, 0.4, 0.6, 0.8, 1],
    legit: [15000, 2500, 800, 300, 96],
    fraud: [1, 2, 6, 11, 16],
  },
}

/** A monitor-style series of live scores for the line chart. */
export const fixtureLiveScores = {
  x: Array.from({ length: 12 }, (_, i) => i + 1),
  y: [0.1, 0.2, 0.12, 0.8, 0.15, 0.1, 0.3, 0.92, 0.2, 0.1, 0.55, 0.18],
}
