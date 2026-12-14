import { Benchmark } from '../components/Benchmark'
import {
  Activity,
  ArrowRight,
  Atom,
  BrainCircuit,
  Droplets,
  FileCode2,
  GitCompare,
  Layers,
  RefreshCw,
} from 'lucide-react'
import { Link } from 'react-router-dom'

import {
  Button,
  CategoryBadge,
  GlassCard,
  MetricCard,
  SectionHeader,
} from '../components/ui'
import { useLabData } from '../context/LabDataContext'

export function DashboardPage() {
  const {
    backendStatus,
    health,
    molecules,
    categories,

    loading,
    benchmark,
    lastSyncedAt,
    refresh,
  } = useLabData()

  const structureReadyCount = molecules.filter((m) =>
    Boolean(m.structure_file),
  ).length

  return (
    <div className="space-y-6 pb-8">
      <SectionHeader
        eyebrow="Research Command Center"
        title="Research Dashboard"
        description="Live overview of the Molecular Fingerprint Lab registry, active chemical categories, and production trajectories."
        actions={
          <>
            {lastSyncedAt && (
              <span className="text-[11px] font-mono-sci text-slate-400">
                Synced {lastSyncedAt}
              </span>
            )}
            <Button
              size="sm"
              variant="secondary"
              onClick={refresh}
              disabled={loading}
              leftIcon={
                <RefreshCw
                  className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`}
                />
              }
            >
              Refresh API
            </Button>
          </>
        }
      />

      {/* Live KPI Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <MetricCard
          label="Registered Molecules"
          value={
            loading
              ? '...'
              : backendStatus === 'online' && health
                ? health.molecules_loaded
                : 'Offline'
          }
          unit={backendStatus === 'online' ? 'in registry' : undefined}
          hint="Fetched live from FastAPI GET /health & /molecules."
          icon={<Atom className="w-4 h-4" />}
          accent="cyan"
        />
        <MetricCard
          label="Molecular Categories"
          value={
            loading
              ? '...'
              : backendStatus === 'online' && health
                ? health.categories_count
                : 'Offline'
          }
          unit={backendStatus === 'online' ? 'classes' : undefined}
          hint="Distinct chemical categories in the registry."
          icon={<Layers className="w-4 h-4" />}
          accent="teal"
        />
        <MetricCard
          label="3D Structure Files"
          value={backendStatus === 'online' ? structureReadyCount : '—'}
          unit="SDF files"
          hint="Registry entries with local SDF coordinates."
          icon={<FileCode2 className="w-4 h-4" />}
          accent="violet"
        />
        <MetricCard
          label="Completed MD Runs"
          value={benchmark?.runs.length ?? '—'}
          unit="trajectories"
          hint="Trajectories in the validated publication."
          icon={<Activity className="w-4 h-4" />}
          accent="amber"
        />
      </div>

      {/* Categories + Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <GlassCard className="p-5 lg:col-span-2 space-y-4">
          <div className="flex items-center justify-between gap-3">
            <div>
              <h2 className="font-display text-lg font-semibold text-slate-100">
                Molecular Categories
              </h2>
              <p className="text-xs text-slate-400">
                Click any category to filter directly in the Molecule Explorer.
              </p>
            </div>
            <Link to="/molecules">
              <Button
                size="sm"
                variant="ghost"
                rightIcon={<ArrowRight className="w-3.5 h-3.5" />}
              >
                View All
              </Button>
            </Link>
          </div>

          {loading ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {[1, 2, 3, 4].map((n) => (
                <div
                  key={n}
                  className="h-24 rounded-xl bg-slate-800/40 animate-pulse border border-slate-800"
                />
              ))}
            </div>
          ) : categories.length > 0 ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {categories.map((cat) => (
                <Link
                  key={cat.id}
                  to={`/molecules?category=${encodeURIComponent(cat.id)}`}
                  className="block rounded-xl p-4 bg-slate-900/55 border border-slate-800/90 hover:border-cyan-400/35 transition-all group"
                >
                  <div className="flex items-center justify-between gap-2 mb-2">
                    <CategoryBadge categoryId={cat.id} label={cat.name} />
                    <span className="font-mono-sci text-xs text-slate-300">
                      {cat.molecule_count}{' '}
                      {cat.molecule_count === 1 ? 'molecule' : 'molecules'}
                    </span>
                  </div>
                  <p className="text-xs text-slate-400 line-clamp-2 leading-relaxed">
                    {cat.description}
                  </p>
                </Link>
              ))}
            </div>
          ) : (
            <div className="rounded-xl border border-dashed border-slate-700 p-6 text-center text-xs text-slate-400">
              Start the FastAPI backend to load live molecular categories.
            </div>
          )}
        </GlassCard>

        <GlassCard className="p-5 space-y-4">
          <h2 className="text-lg font-semibold">Publication status</h2>
          <p className="text-sm text-slate-400">
            Measurements cover molecules with validated production records.
          </p>
          {benchmark &&
            Object.keys(benchmark.stats).map((m) => (
              <div
                key={m}
                className="flex justify-between text-sm border-t border-slate-800 pt-3"
              >
                <span>{m}</span>
                <span className="text-teal-300">
                  {benchmark.runs.filter((r) => r.molecule === m).length} runs
                </span>
              </div>
            ))}
          <p className="text-sm">
            ML evaluation ·{' '}
            {benchmark?.ml_status ??
              (loading ? 'Loading' : 'See benchmark status')}
          </p>
          <Link className="lab-action" to="/results">
            Inspect results →
          </Link>
        </GlassCard>
      </div>

      <Benchmark mode="dashboard" />
      {/* Quick Module Shortcuts */}
      <GlassCard className="p-5">
        <div className="text-xs font-mono-sci uppercase tracking-wider text-slate-400 mb-3">
          Quick Module Navigation
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
          {[
            { to: '/molecules', label: 'Molecule Explorer', icon: Atom },
            { to: '/hydration', label: 'Hydration Analysis', icon: Droplets },
            { to: '/compare', label: 'Comparison Lab', icon: GitCompare },
            { to: '/ml-lab', label: 'Machine Learning', icon: BrainCircuit },
            { to: '/simulations', label: 'Simulation records', icon: Activity },
          ].map((mod) => {
            const Icon = mod.icon
            return (
              <Link
                key={mod.to}
                to={mod.to}
                className="flex items-center gap-2.5 p-3 rounded-xl bg-slate-900/60 border border-slate-800 hover:border-cyan-400/35 text-xs font-medium text-slate-200 hover:text-cyan-200 transition"
              >
                <Icon className="w-4 h-4 text-cyan-400 shrink-0" />
                <span className="truncate">{mod.label}</span>
              </Link>
            )
          })}
        </div>
      </GlassCard>
    </div>
  )
}
