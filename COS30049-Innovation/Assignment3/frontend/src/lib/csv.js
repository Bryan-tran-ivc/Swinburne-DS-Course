/**
 * csv.js - small CSV helpers for the batch upload: reading the header line, checking a
 * file before it is sent, and writing CSV text and files (the template and the list of
 * row errors).
 *
 * Why client-side checks at all: the server validates everything again, but a wrong file
 * type, an oversized file or a misspelt column name can be reported instantly, without
 * waiting for an upload.
 */

/** Largest file the server accepts. */
export const MAX_BATCH_BYTES = 2 * 1024 * 1024
/** Largest number of data rows the server accepts. */
export const MAX_BATCH_ROWS = 2000

/**
 * Quote one CSV cell when it contains a comma, a quote or a line break.
 * @param {unknown} value
 * @returns {string}
 */
export function csvCell(value) {
  const text = value === null || value === undefined ? '' : String(value)
  return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text
}

/**
 * Build CSV text from a header and rows of values.
 * @param {string[]} header
 * @param {Array<Array<unknown>>} rows
 * @returns {string} text with Windows line endings (what spreadsheet programs expect)
 */
export function toCsv(header, rows) {
  return `${[header, ...rows].map((row) => row.map(csvCell).join(',')).join('\r\n')}\r\n`
}

/**
 * Split the first line of a CSV into column names (handles quoted names).
 * @param {string} line
 * @returns {string[]}
 */
export function parseHeaderLine(line) {
  const names = []
  let current = ''
  let quoted = false
  for (let i = 0; i < line.length; i += 1) {
    const ch = line[i]
    if (quoted) {
      if (ch === '"' && line[i + 1] === '"') {
        current += '"'
        i += 1
      } else if (ch === '"') quoted = false
      else current += ch
    } else if (ch === '"') quoted = true
    else if (ch === ',') {
      names.push(current.trim())
      current = ''
    } else current += ch
  }
  names.push(current.trim())
  return names
}

/**
 * Save text or a Blob as a file through a temporary link (the standard way to start a
 * download from a button).
 * @param {Blob|string} content
 * @param {string} filename
 * @param {string} [type='text/csv;charset=utf-8']
 */
export function downloadFile(content, filename, type = 'text/csv;charset=utf-8') {
  const blob = content instanceof Blob ? content : new Blob([content], { type })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

/**
 * Which columns a file may use for a dataset, and which are needed.
 * @param {{input_mode?: string, fields: object[]}} schema - GET /api/datasets/{dataset}/schema
 * @returns {{allowed: string[], required: string[], sampleOnly: boolean}}
 */
export function batchColumns(schema) {
  const fields = schema.fields || []
  const sampleOnly = schema.input_mode === 'sample' || fields.length === 0
  return {
    allowed: [...fields.map((f) => f.name), 'entity_id', 'base_sample_id'],
    required: sampleOnly ? ['base_sample_id'] : fields.filter((f) => f.required).map((f) => f.name),
    sampleOnly,
  }
}

/**
 * Build the downloadable template: a header and one example row from the schema.
 * Main and history fields are included; advanced fields (for example V1-V28) can be
 * added by name. A dataset that only takes samples gets a base_sample_id column.
 * @param {{input_mode?: string, fields: object[]}} schema
 * @returns {string} CSV text
 */
export function buildTemplate(schema) {
  const { sampleOnly } = batchColumns(schema)
  if (sampleOnly) return toCsv(['base_sample_id'], [[1]])
  const fields = schema.fields.filter((f) => f.group !== 'advanced')
  const header = [...fields.map((f) => f.name), 'entity_id']
  const example = [...fields.map((f) => (f.default === null || f.default === undefined ? '' : f.default)), '']
  return toCsv(header, [example])
}

/**
 * Check a chosen file before upload: UTF-8 text, a header, known columns, the needed
 * columns, and the row limit. Returns plain problems the dialog can list.
 * @param {File} file
 * @param {{input_mode?: string, fields: object[]}} schema
 * @returns {Promise<{ok: boolean, problems: string[], rows: number, columns: string[]}>}
 */
export async function checkBatchFile(file, schema) {
  const problems = []
  let text
  try {
    // fatal: true makes the decoder throw on bytes that are not valid UTF-8.
    text = new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer())
  } catch {
    return { ok: false, problems: ['The file is not UTF-8 text. Save it as “CSV UTF-8” and try again.'], rows: 0, columns: [] }
  }
  if (text.charCodeAt(0) === 0xfeff) text = text.slice(1) // a byte-order mark from Excel is allowed
  const lines = text.split(/\r\n|\n|\r/)
  while (lines.length > 0 && lines[lines.length - 1].trim() === '') lines.pop()
  if (lines.length === 0) {
    return { ok: false, problems: ['The file is empty. It needs a header line and at least one row.'], rows: 0, columns: [] }
  }

  const columns = parseHeaderLine(lines[0])
  const rows = lines.length - 1
  const { allowed, required } = batchColumns(schema)

  const unknown = columns.filter((c) => c && !allowed.includes(c))
  if (unknown.length > 0) {
    problems.push(`Unknown column${unknown.length > 1 ? 's' : ''}: ${unknown.join(', ')}. Use the template for the exact column names.`)
  }
  const duplicates = columns.filter((c, i) => c && columns.indexOf(c) !== i)
  if (duplicates.length > 0) problems.push(`Column repeated: ${[...new Set(duplicates)].join(', ')}.`)

  // A sample column lets a row start from a stored sample, so the other columns are then optional.
  if (!columns.includes('base_sample_id')) {
    const missing = required.filter((name) => !columns.includes(name))
    if (missing.length > 0) problems.push(`Missing column${missing.length > 1 ? 's' : ''}: ${missing.join(', ')}.`)
  }
  if (rows === 0) problems.push('There are no data rows below the header.')
  if (rows > MAX_BATCH_ROWS) {
    problems.push(`The file has ${rows.toLocaleString('en-AU')} rows. The limit is ${MAX_BATCH_ROWS.toLocaleString('en-AU')}.`)
  }
  return { ok: problems.length === 0, problems, rows, columns }
}
