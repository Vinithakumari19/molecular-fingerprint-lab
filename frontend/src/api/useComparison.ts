import { useEffect, useState } from 'react'
import { labApi } from './client'
import type { CompareResponse } from '../types/chemistry'

export const comparisonKeys = ['water_count', 'hydrogen_bonds', 'rdf_peak']

export function useComparison(ids: string[], sync: string | null) {
  const [a, b] = ids.length === 2 ? ids : []
  const key = JSON.stringify([a, b, sync])
  const [result, set] = useState<{
    key: string
    response: CompareResponse
  } | null>(null)
  useEffect(() => {
    set(null)
    if (!a || !b || !sync || a === b) return
    const c = new AbortController()
    labApi
      .getComparison(a, b, c.signal)
      .then((response) => {
        if (
          !['success', 'error', 'data_not_available'].includes(
            response?.status,
          ) ||
          (response.message != null && typeof response.message !== 'string') ||
          (response.status === 'success' &&
            !comparisonKeys.every((k) =>
              [a, b].every((m) =>
                Number.isFinite(response.comparison?.[k]?.[m]),
              ),
            ))
        ) {
          throw Error('Invalid comparison response.')
        }
        if (!c.signal.aborted) set({ key, response })
      })
      .catch((err) => {
        if (!c.signal.aborted)
          set({ key, response: { status: 'error', message: err.message } })
      })
    return () => c.abort()
  }, [key, a, b, sync])
  if (!a || !b || a === b || !sync) return null
  return result?.key === key ? result.response : null
}
