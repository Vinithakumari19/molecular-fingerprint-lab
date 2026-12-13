import type {
  CategoriesResponse,
  CompareResponse,
  HealthResponse,
  MoleculeRecord,
  MoleculesResponse,
} from '../types/chemistry'

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ?? '/api'
).replace(/\/$/, '')

export class ApiError extends Error {
  status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export async function requestJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const url = `${API_BASE_URL}${path}`
  let response: Response

  try {
    response = await fetch(url, {
      method: 'GET',
      headers: { Accept: 'application/json' },
      signal,
    })
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw err
    }
    throw new ApiError(
      'Unable to reach the FastAPI backend. Ensure uvicorn is running on port 8000.',
      0,
    )
  }

  if (!response.ok) {
    let detail = `Request failed with status ${response.status}`
    try {
      const errBody = (await response.json()) as { detail?: string }
      if (errBody?.detail) {
        detail = errBody.detail
      }
    } catch {
      // Ignore JSON parse failures on non-JSON error responses
    }
    throw new ApiError(detail, response.status)
  }

  return (await response.json()) as T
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

  getMolecule(moleculeId: string, signal?: AbortSignal): Promise<MoleculeRecord> {
    return requestJson<MoleculeRecord>(
      `/molecules/${encodeURIComponent(moleculeId)}`,
      signal,
    )
  },

  getCategories(signal?: AbortSignal): Promise<CategoriesResponse> {
    return requestJson<CategoriesResponse>('/categories', signal)
  },

  getComparison(signal?: AbortSignal): Promise<CompareResponse> {
    return requestJson<CompareResponse>('/compare', signal)
  },
}
