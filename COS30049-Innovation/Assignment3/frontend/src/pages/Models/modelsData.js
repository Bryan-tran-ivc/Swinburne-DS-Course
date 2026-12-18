/**
 * modelsData.js - the ONE place where the Models page gets its data.
 *
 * Two requests are combined:
 *   GET /api/analytics/models   the Assignment 2 metrics of every model of every dataset
 *                               (the source of each model's threshold, validation and test numbers)
 *   GET /api/datasets           the static facts of each dataset (kind, input mode, entity,
 *                               fraud rates, replay) that the metrics endpoint does not carry
 * The page and its components only see the normalised shape described here.
 *
 * Normalised shape of one dataset:
 *   { key, name, kind, inputMode, entity, facts, replay, finalModel,
 *     models:    [{ key, name, family, learningType, scoreKind, description, isFinal,
 *                   threshold, validation, test }],   // classifiers, clustering, anomaly
 *     regressor: { name, description, validation, test } | null }
 * `validation` and `test` are objects with `precision`, `recall`, `f1`, `pr_auc` (or the
 * regression metrics for the regressor), or null where Assignment 2 logged nothing.
 */
import { getModelMetrics } from '../../api/analytics.js'
import { listDatasets } from '../../api/datasets.js'
import { LEARNING_TYPES } from '../../lib/datasetInfo.js'

/**
 * Convert one model of the metrics endpoint into the normalised shape.
 * @param {object} model - entry of `models` in GET /api/analytics/models
 * @returns {object}
 */
function normaliseModel(model) {
  return {
    key: model.key,
    name: model.name,
    family: model.family,
    learningType: LEARNING_TYPES[model.family] || 'Unknown',
    scoreKind: model.score_kind,
    description: model.description,
    isFinal: Boolean(model.is_final),
    threshold: model.threshold ?? null,
    validation: model.validation || null,
    test: model.test || null,
  }
}

/**
 * Convert one dataset into the normalised shape.
 * @param {object} dataset - catalog dataset entry (static facts)
 * @param {object[]} models - the same dataset's `models` from the metrics endpoint
 * @returns {object}
 */
function normaliseDataset(dataset, models) {
  const regressor = models.find((m) => m.family === 'regression')
  return {
    key: dataset.key,
    name: dataset.name,
    kind: dataset.kind,
    inputMode: dataset.input_mode,
    entity: dataset.entity,
    facts: dataset.facts,
    replay: dataset.replay,
    finalModel: dataset.final_model,
    models: models.filter((m) => m.family !== 'regression').map(normaliseModel),
    regressor: regressor
      ? {
          name: regressor.name,
          description: regressor.description,
          validation: regressor.validation || null,
          test: regressor.test || null,
        }
      : null,
  }
}

/**
 * Load the model catalog and metrics, grouped by portfolio for the dataset picker.
 * @param {{signal?: AbortSignal}} [options]
 * @returns {Promise<object[]>} normalised datasets, real ones first (server order)
 */
export async function loadModelOverview({ signal } = {}) {
  const [catalog, metrics] = await Promise.all([listDatasets({ signal }), getModelMetrics({}, { signal })])
  const modelsByDataset = new Map(metrics.datasets.map((entry) => [entry.dataset, entry.models]))
  return catalog.datasets.map((dataset) => normaliseDataset(dataset, modelsByDataset.get(dataset.key) || []))
}
