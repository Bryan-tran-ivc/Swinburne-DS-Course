/**
 * useAsync.js - a small hook that gives a component loading, error and data state
 * for one API call, with cancellation.
 *
 * Usage:
 *   const { data, error, loading, reload } = useAsync(
 *     ({ signal }) => getSchema(dataset, { signal }),
 *     [dataset],
 *   )
 *
 * Rules the hook follows:
 *  - The function runs on mount and again whenever a value in `deps` changes.
 *  - The previous request is aborted when the deps change or the component unmounts,
 *    and its late answer is ignored, so an old response can never overwrite a new one.
 *  - `deps` must contain only simple values (strings, numbers, booleans, or plain
 *    objects/arrays of them). They are compared by their JSON text, which lets the
 *    caller write an inline function without wrapping it in useCallback.
 *  - `error` is the standard ApiError object from api/client.js.
 *  - `reload()` runs the call again with the same deps (the "Retry" button).
 *
 * Implementation note: "loading" is derived (the stored result belongs to an older
 * request key) instead of being set inside the effect. That avoids a synchronous
 * setState in an effect, which React warns against.
 */
import { useEffect, useRef, useState } from 'react'
import { normaliseError } from '../api/client.js'

/**
 * Run an async function and track its state.
 * @template T
 * @param {(context: {signal: AbortSignal}) => Promise<T>} asyncFn - the call to make
 * @param {unknown[]} [deps] - values that trigger a new call when they change
 * @param {{enabled?: boolean}} [options] - set enabled:false to wait (e.g. until an id is known)
 * @returns {{data: T|null, error: object|null, loading: boolean, reload: () => void}}
 */
export function useAsync(asyncFn, deps = [], options = {}) {
  const { enabled = true } = options
  const [reloadToken, setReloadToken] = useState(0)
  const [result, setResult] = useState({ key: null, data: null, error: null })

  // Keep the latest function in a ref so the effect does not need it as a dependency.
  const fnRef = useRef(asyncFn)
  useEffect(() => {
    fnRef.current = asyncFn
  })

  const key = `${JSON.stringify(deps)}#${reloadToken}`

  useEffect(() => {
    if (!enabled) return undefined
    const controller = new AbortController()
    fnRef.current({ signal: controller.signal }).then(
      (data) => {
        if (!controller.signal.aborted) setResult({ key, data, error: null })
      },
      (err) => {
        if (controller.signal.aborted) return
        const apiError = normaliseError(err)
        if (apiError.code === 'cancelled') return
        setResult({ key, data: null, error: apiError })
      },
    )
    return () => controller.abort()
  }, [key, enabled])

  const current = result.key === key
  return {
    data: current ? result.data : null,
    error: current ? result.error : null,
    loading: enabled && !current,
    reload: () => setReloadToken((token) => token + 1),
  }
}
