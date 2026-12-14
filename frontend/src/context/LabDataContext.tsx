import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from 'react'
import { ApiError, labApi, requestJson } from '../api/client'
import { parseBenchmark, type Results } from '../api/publication'
import type { BackendConnectionState } from '../components/layout/AppShell'
import type {
  CategorySummary,
  HealthResponse,
  MoleculeRecord,
} from '../types/chemistry'

interface LabDataContextValue {
  backendStatus: BackendConnectionState
  health: HealthResponse | null
  molecules: MoleculeRecord[]
  categories: CategorySummary[]
  benchmark: Results | null
  benchmarkError: string | null
  loading: boolean
  error: string | null
  lastSyncedAt: string | null
  refresh: () => void
}

const LabDataContext = createContext<LabDataContextValue | undefined>(undefined)

export function LabDataProvider({ children }: { children: ReactNode }) {
  const [backendStatus, setBackendStatus] =
    useState<BackendConnectionState>('checking')
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [molecules, setMolecules] = useState<MoleculeRecord[]>([])
  const [categories, setCategories] = useState<CategorySummary[]>([])
  const [benchmark, setBenchmark] = useState<Results | null>(null)
  const [benchmarkError, setBenchmarkError] = useState<string | null>(null)
  const [loading, setLoading] = useState<boolean>(true)
  const [error, setError] = useState<string | null>(null)
  const [lastSyncedAt, setLastSyncedAt] = useState<string | null>(null)
  const [reloadTick, setReloadTick] = useState(0)

  const refresh = useCallback(() => {
    setReloadTick((prev) => prev + 1)
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    let active = true

    async function load() {
      setLoading(true)
      setBenchmark(null)
      setBenchmarkError(null)
      setLastSyncedAt(null)
      setHealth(null)
      setCategories([])
      setMolecules([])
      setError(null)
      setBackendStatus('checking')

      try {
        const [healthData, moleculesData, categoriesData] = await Promise.all([
          labApi.getHealth(controller.signal),
          labApi.getMolecules(undefined, controller.signal),
          labApi.getCategories(controller.signal),
        ])

        if (!active) return
        if (
          healthData?.status !== 'healthy' ||
          !Array.isArray(moleculesData?.molecules) ||
          !Array.isArray(categoriesData?.categories) ||
          healthData.molecules_loaded !== moleculesData.molecules.length ||
          healthData.categories_count !== categoriesData.categories.length ||
          !moleculesData.molecules.every(
            (m) =>
              Number.isFinite(m?.molecular_weight) &&
              [
                m.id,
                m.name,
                m.formula,
                m.smiles,
                m.description,
                m.category,
              ].every((x) => typeof x === 'string'),
          ) ||
          !categoriesData.categories.every(
            (c) =>
              typeof c?.id === 'string' &&
              typeof c.name === 'string' &&
              Number.isInteger(c.molecule_count),
          )
        ) {
          throw new ApiError('Registry data failed validation.', 502)
        }
        setHealth(healthData)
        setMolecules(moleculesData.molecules)
        setCategories(categoriesData.categories)
        void requestJson<unknown>('/benchmark', controller.signal)
          .then(parseBenchmark)
          .then((result) => {
            if (active) setBenchmark(result)
          })
          .catch((err) => {
            if (active)
              setBenchmarkError(
                err instanceof ApiError
                  ? err.message
                  : 'Incomplete or invalid production results. Check the run records and RDF bins.',
              )
          })
        setBackendStatus('online')
        setLastSyncedAt(new Date().toLocaleTimeString())
      } catch (err) {
        if (!active) return
        if (err instanceof DOMException && err.name === 'AbortError') return

        setBackendStatus('offline')
        setHealth(null)
        setMolecules([])
        setCategories([])
        setBenchmarkError('The registry is unavailable.')
        setError(
          err instanceof ApiError
            ? err.message
            : 'Failed to connect to the FastAPI backend.',
        )
      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }

    void load()

    return () => {
      active = false
      controller.abort()
    }
  }, [reloadTick])

  return (
    <LabDataContext.Provider
      value={{
        backendStatus,
        health,
        molecules,
        categories,
        benchmark,
        benchmarkError,
        loading,
        error,
        lastSyncedAt,
        refresh,
      }}
    >
      {children}
    </LabDataContext.Provider>
  )
}

export function useLabData(): LabDataContextValue {
  const ctx = useContext(LabDataContext)
  if (!ctx) {
    throw new Error('useLabData must be used inside LabDataProvider')
  }
  return ctx
}
