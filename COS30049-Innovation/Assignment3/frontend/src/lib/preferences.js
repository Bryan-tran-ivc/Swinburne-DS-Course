/**
 * preferences.js - remember small per-browser choices (last dataset and model).
 *
 * localStorage can throw (private windows, blocked site data) or hold broken text, so
 * every access is wrapped: the app must work the same without it, only without memory.
 */

const KEY = 'fraudlens.lastChoice'

/**
 * Read the remembered dataset and model.
 * @returns {{dataset: string|null, model: string|null}}
 */
export function loadChoice(userId) {
  try {
    const parsed = JSON.parse(window.localStorage.getItem(userId == null ? KEY : KEY + '.' + userId) || '{}')
    return {
      dataset: typeof parsed.dataset === 'string' ? parsed.dataset : null,
      model: typeof parsed.model === 'string' ? parsed.model : null,
    }
  } catch {
    return { dataset: null, model: null }
  }
}

/**
 * Remember the dataset and model the analyst used last.
 * @param {{dataset: string, model: string|null}} choice
 */
export function saveChoice(choice, userId) {
  try {
    window.localStorage.setItem(userId == null ? KEY : KEY + '.' + userId, JSON.stringify(choice))
  } catch {
    // Storage unavailable: the choice is simply not remembered.
  }
}
