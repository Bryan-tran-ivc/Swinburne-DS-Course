/**
 * useDatasetChoice.js - load the dataset catalog and work out which dataset (and model)
 * a page should show.
 *
 * Order of precedence, the same as the Check page: the value in the page's URL, then
 * the choice remembered in this browser (shared by every page through lib/preferences.js),
 * then the Xente dataset. A remembered model only applies to the dataset it was
 * remembered with. Unknown values (a typo in a link) fall back instead of breaking.
 *
 * The page keeps the URL up to date; this hook only reads it and remembers the result.
 */
import { useReportPortfolio } from '../layout/PortfolioScope.jsx'
import { useAuth } from '../auth/AuthContext.jsx'
import { useEffect } from 'react'
import { listDatasets } from '../api/datasets.js'
import { scoringModels } from '../lib/datasetInfo.js'
import { loadChoice, saveChoice } from '../lib/preferences.js'
import { useAsync } from './useAsync.js'

/** Dataset used when nothing else is known. */
const DEFAULT_DATASET = 'xente'

/**
 * @param {object} [wanted]
 * @param {string|null} [wanted.dataset] - dataset key from the URL
 * @param {string|null} [wanted.model] - model key from the URL (ignored unless `withModel`)
 * @param {boolean} [wanted.withModel=false] - true for pages that also pick a model
 * @param {boolean} [wanted.rememberModel=true] - false for a page that should open on the dataset's final model
 *        (the live monitor) instead of the model last used elsewhere; the URL still wins, and the model
 *        remembered by the other pages is left alone
 * @returns {{catalog: ReturnType<typeof useAsync>, datasets: object[]|null, dataset: object|null, modelKey: string|null}}
 *          `dataset` is the catalog entry; `modelKey` is null when `withModel` is false
 */
export function useDatasetChoice({ dataset: wantedDataset, model: wantedModel, withModel = false, rememberModel = true } = {}) {
  const { user } = useAuth()
  const catalog = useAsync(({ signal }) => listDatasets({ signal }), [])
  const datasets = catalog.data ? catalog.data.datasets : null

  let dataset = null
  let modelKey = null
  if (datasets && datasets.length > 0) {
    const stored = loadChoice(user?.id)
    const key = wantedDataset || stored.dataset
    dataset = datasets.find((d) => d.key === key) || datasets.find((d) => d.key === DEFAULT_DATASET) || datasets[0]
    if (withModel) {
      const candidate = wantedModel || (rememberModel && stored.dataset === dataset.key ? stored.model : null)
      modelKey = scoringModels(dataset).some((m) => m.key === candidate) ? candidate : dataset.final_model
    }
  }

  // Remember the choice for the other pages. A page without a model picker keeps the
  // model remembered for the same dataset so it does not erase the Check page's choice.
  useReportPortfolio(dataset?.name, dataset?.key)
  const datasetKey = dataset ? dataset.key : null
  useEffect(() => {
    if (!datasetKey) return
    const stored = loadChoice(user?.id)
    if (withModel && rememberModel) saveChoice({ dataset: datasetKey, model: modelKey }, user?.id)
    else saveChoice({ dataset: datasetKey, model: stored.dataset === datasetKey ? stored.model : null }, user?.id)
  }, [datasetKey, modelKey, withModel, rememberModel, user?.id])

  return { catalog, datasets, dataset, modelKey }
}
