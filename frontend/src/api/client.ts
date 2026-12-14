import type {
  CategoriesResponse,
  CompareResponse,
  HealthResponse,
  MoleculeRecord,
  MoleculesResponse,
} from '../types/chemistry'

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '/api').replace(
  /\/$/,
  '',
)

export class ApiError extends Error {
  status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export async function requestJson<T>(
  path: string,
  signal?: AbortSignal,
): Promise<T> {
  const deadline = AbortSignal.timeout(15000)
  try {
    const response = await fetch(API_BASE_URL + path, {
      headers: { Accept: 'application/json' },
      signal: signal ? AbortSignal.any([signal, deadline]) : deadline,
    })
    const body: unknown = await response.json().catch((err) => {
      if (!response.ok) return null
      throw err
    })
    if (!response.ok) {
      const detail = (body as { detail?: unknown } | null)?.detail
      throw new ApiError(
        typeof detail === 'string'
          ? detail
          : 'Request failed (HTTP ' + response.status + ').',
        response.status,
      )
    }
    return body as T
  } catch (err) {
    if (signal?.aborted || err instanceof ApiError) throw err
    if (deadline.aborted)
      throw new ApiError(
        'The API timed out after 15 seconds. Please retry.',
        408,
      )
    if (err instanceof SyntaxError)
      throw new ApiError('The API returned invalid JSON.', 502)
    throw new ApiError('Could not reach the API on port 8000.', 0)
  }
}

export const labApi = {
  getHealth(signal?: AbortSignal): Promise<HealthResponse> {
    return requestJson<HealthResponse>('/health', signal)
  },

  getMolecules(
    params?: { category?: string; search?: string },
    signal?: AbortSignal,
  ): Promise<MoleculesResponse> {
    const query = new URLSearchParams()
    if (params?.category) {
      query.set('category', params.category)
    }
    if (params?.search?.trim()) {
      query.set('search', params.search.trim())
    }
    const qs = query.toString()
    return requestJson<MoleculesResponse>(
      qs ? `/molecules?${qs}` : '/molecules',
      signal,
    )
  },

  getMolecule(
    moleculeId: string,
    signal?: AbortSignal,
  ): Promise<MoleculeRecord> {
    return requestJson<MoleculeRecord>(
      `/molecules/${encodeURIComponent(moleculeId)}`,
      signal,
    )
  },

  getCategories(signal?: AbortSignal): Promise<CategoriesResponse> {
    return requestJson<CategoriesResponse>('/categories', signal)
  },

  getComparison(
    a: string,
    b: string,
    signal?: AbortSignal,
  ): Promise<CompareResponse> {
    return requestJson<CompareResponse>(
      '/compare?' + new URLSearchParams({ molecule_a: a, molecule_b: b }),
      signal,
    )
  },
}
