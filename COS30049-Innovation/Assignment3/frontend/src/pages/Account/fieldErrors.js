/**
 * fieldErrors.js - split an API error into per-field messages and a general message.
 */

/**
 * @param {{message: string, fields?: Array<{field: string, message: string}>}} error - ApiError from the API client
 * @returns {{byField: Record<string, string>, message: string|null}} the first message per field; `message`
 *          only when no field was named
 */
export function fieldErrors(error) {
  const byField = {}
  for (const item of error.fields || []) if (!byField[item.field]) byField[item.field] = item.message
  return { byField, message: error.fields && error.fields.length ? null : error.message }
}
