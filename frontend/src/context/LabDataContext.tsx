import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from 'react'
import { ApiError, labApi } from '../api/client'
import type { BackendConnectionState } from '../components/layout/AppShell'
import type {
  CategorySummary,
  CompareResponse,
  HealthResponse,
  MoleculeRecord,
} from '../types/chemistry'

interface LabDataContextValue {
  backendStatus: BackendConnectionState
  health: HealthResponse | null
  molecules: MoleculeRecord[]
  categories: CategorySummary[]
  compareStatus: CompareResponse | null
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
  const [compareStatus, setCompareStatus] = useState<CompareResponse | null>(null)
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
      setError(null)
      setBackendStatus('checking')

      try {
        const [healthData, moleculesData, categoriesData, compareData] =
          await Promise.all([
            labApi.getHealth(controller.signal),
            labApi.getMolecules(undefined, controller.signal),
            labApi.getCategories(controller.signal),
            labApi.getComparison(controller.signal).catch(() => null),
          ])

        if (!active) return
        setHealth(healthData)
        setMolecules(moleculesData.molecules)
        setCategories(categoriesData.categories)
        setCompareStatus(compareData)
        setBackendStatus('online')
        setLastSyncedAt(new Date().toLocaleTimeString())
      } catch (err) {
        if (!active) return
        if (err instanceof DOMException && err.name === 'AbortError') return

        setBackendStatus('offline')
        setHealth(null)
        setMolecules([])
        setCategories([])
        setCompareStatus(null)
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
        compareStatus,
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
