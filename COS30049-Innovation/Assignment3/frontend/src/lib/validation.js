/**
 * validation.js - pure form validation rules for the schema-driven form.
 *
 * "Pure" means no React and no network here: every function takes plain values and
 * returns plain values, so the rules can be read, explained and tested on their own.
 *
 * The rules mirror the server's HARD LIMITS, which are errors:
 *   missing required field, wrong type, non-finite number, amount not above zero,
 *   hour outside 0-24, weekday outside 0-6, category not in `options`.
 * Values outside the TRAINING RANGE (`min`/`max` of the field) but inside the hard
 * limits are only WARNINGS: the server still scores them but the result is less
 * reliable. The server stays the final judge; anything it rejects comes back as a
 * 422 and is shown inline by DynamicForm.
 *
 * Raw values: the form keeps what the user typed. Numbers are strings (so "12." can
 * be typed), booleans are true/false, categories are strings.
 */

/** Hard limits that apply to a field by name, independent of the training range. */
export const HARD_LIMITS = {
  hour: { min: 0, max: 24 },
  weekday: { min: 0, max: 6 },
}

/**
 * Is the raw value empty (nothing typed / nothing chosen)?
 * @param {unknown} raw
 * @returns {boolean}
 */
export function isBlank(raw) {
  return raw === undefined || raw === null || (typeof raw === 'string' && raw.trim() === '')
}

/**
 * Turn typed text into a number. Spaces and thousands commas are ignored.
 * Returns NaN when the text is not a number at all; Infinity is returned as-is so
 * the caller can report it as "not finite".
 * @param {string|number} raw
 * @returns {number}
 */
export function parseNumber(raw) {
  if (typeof raw === 'number') return raw
  const cleaned = String(raw).replace(/[\s,]/g, '')
  if (cleaned === '') return NaN
  return Number(cleaned)
}

/**
 * Format a number for use inside a message.
 * @param {number} n
 * @returns {string}
 */
function show(n) {
  return Number.isInteger(n) ? String(n) : String(Number(n.toPrecision(6)))
}

/**
 * Validate one field.
 * @param {object} field - schema field
 * @param {unknown} raw - the raw value held by the form
 * @returns {{error: string|null, warning: string|null}}
 */
export function validateField(field, raw) {
  const label = field.label || field.name

  // Booleans are always valid: an unticked box simply means false.
  if (field.type === 'boolean') return { error: null, warning: null }

  if (isBlank(raw)) {
    return { error: field.required ? `${label} is required.` : null, warning: null }
  }

  if (field.type === 'category') {
    const options = field.options || []
    const allowed = options.some((option) => String(option) === String(raw))
    return { error: allowed ? null : `Choose one of the listed options for ${label}.`, warning: null }
  }

  // number and integer
  const value = parseNumber(raw)
  if (Number.isNaN(value)) return { error: `${label} must be a number.`, warning: null }
  if (!Number.isFinite(value)) return { error: `${label} must be a finite number.`, warning: null }
  if (field.type === 'integer' && !Number.isInteger(value)) {
    return { error: `${label} must be a whole number.`, warning: null }
  }

  // Hard limits by name (hour, weekday).
  const hard = HARD_LIMITS[field.name]
  if (hard && (value < hard.min || value > hard.max)) {
    return { error: `${label} must be between ${hard.min} and ${hard.max}.`, warning: null }
  }

  // Amounts: the server rejects amounts that are not above zero when the dataset's
  // amounts are all positive. The client cannot see that rule directly, so it infers
  // it from the training range: a minimum above 0 means zero is invalid, a minimum of
  // 0 means negative is invalid. (Xente's signed amount has a negative minimum, so
  // nothing is blocked there.) Edge cases are left to the server's 422.
  if (field.name === 'amount' && typeof field.min === 'number') {
    if ((field.min > 0 && value <= 0) || (field.min >= 0 && value < 0)) {
      // A minimum of exactly 0 (ULB, BankSim) means a payment of 0 is real data and is accepted.
      return { error: field.min > 0 ? `${label} must be above 0.` : `${label} must be 0 or more.`, warning: null }
    }
  }

  // Training range: a warning only.
  let warning = null
  if (typeof field.min === 'number' && value < field.min) {
    warning = `${label} is below the training range (lowest seen: ${show(field.min)}). The score may be less reliable.`
  } else if (typeof field.max === 'number' && value > field.max) {
    warning = `${label} is above the training range (highest seen: ${show(field.max)}). The score may be less reliable.`
  }
  return { error: null, warning }
}

/**
 * Validate every field of a form.
 * @param {object[]} fields - schema fields
 * @param {Record<string, unknown>} values - raw values by field name
 * @returns {{errors: Record<string,string>, warnings: Record<string,string>}}
 */
export function validateForm(fields, values) {
  const errors = {}
  const warnings = {}
  for (const field of fields) {
    const result = validateField(field, values[field.name])
    if (result.error) errors[field.name] = result.error
    if (result.warning) warnings[field.name] = result.warning
  }
  return { errors, warnings }
}

/**
 * Convert one raw value to the JSON type the API expects.
 * Returns undefined when the field is blank (so it is left out of the request).
 * @param {object} field
 * @param {unknown} raw
 * @returns {number|string|boolean|undefined}
 */
export function coerceValue(field, raw) {
  if (field.type === 'boolean') return Boolean(raw)
  if (isBlank(raw)) return undefined
  if (field.type === 'category') {
    // Send the option exactly as the schema lists it (it may be a number there).
    const match = (field.options || []).find((option) => String(option) === String(raw))
    return match === undefined ? String(raw) : match
  }
  return parseNumber(raw)
}

/**
 * Build the `fields` object of a prediction request.
 *
 * When the request starts from a sample (`base_sample_id`), only the fields the user
 * changed are sent, because the server fills in everything else from the sample.
 * Otherwise every non-blank field is sent.
 *
 * @param {object[]} fields - schema fields
 * @param {Record<string, unknown>} values - raw values by field name
 * @param {{onlyNames?: Iterable<string>|null}} [options] - when given, send only these names
 * @returns {Record<string, number|string|boolean>}
 */
export function buildFieldsPayload(fields, values, options = {}) {
  const only = options.onlyNames ? new Set(options.onlyNames) : null
  const payload = {}
  for (const field of fields) {
    if (only && !only.has(field.name)) continue
    const value = coerceValue(field, values[field.name])
    if (value !== undefined) payload[field.name] = value
  }
  return payload
}

/**
 * Turn the API's `fields` error list into a lookup by field name.
 * If a field has several messages they are joined.
 * @param {{field: string, message: string}[]} list
 * @returns {Record<string,string>}
 */
export function errorsFromServer(list) {
  const map = {}
  for (const item of list || []) {
    const key = item.field || ''
    map[key] = map[key] ? `${map[key]} ${item.message}` : item.message
  }
  return map
}

/**
 * Initial raw values for a form: the field default as text (numbers) or as-is.
 * @param {object[]} fields
 * @param {Record<string, unknown>} [overrides] - e.g. the inputs of a loaded sample
 * @returns {Record<string, unknown>}
 */
export function initialValues(fields, overrides = {}) {
  const values = {}
  for (const field of fields) {
    const source = field.name in overrides ? overrides[field.name] : field.default
    if (field.type === 'boolean') values[field.name] = Boolean(source)
    else values[field.name] = source === undefined || source === null ? '' : String(source)
  }
  return values
}
