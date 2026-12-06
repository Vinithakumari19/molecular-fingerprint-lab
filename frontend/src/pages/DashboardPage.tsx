import {
  Activity,
  ArrowRight,
  Atom,
  BrainCircuit,
  CheckCircle2,
  Clock,
  Droplets,
  FileCode2,
  GitCompare,
  Layers,
  RefreshCw,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { BackendStatusBanner } from '../components/BackendStatusBanner'
import {
  Button,
  CategoryBadge,
  GlassCard,
  MetricCard,
  SampleBadge,
  SectionHeader,
  StatusBadge,
} from '../components/ui'
import { useLabData } from '../context/LabDataContext'

// Illustrative preview series only — clearly labelled in the UI.
const SAMPLE_RDF_SERIES = [
  { r: 2.0, g: 0.0 },
  { r: 2.4, g: 0.45 },
  { r: 2.75, g: 2.35 },
  { r: 3.15, g: 1.15 },
  { r: 3.6, g: 0.78 },
  { r: 4.3, g: 1.24 },
  { r: 5.0, g: 0.96 },
  { r: 5.8, g: 1.02 },
]

const SAMPLE_COMPARISON_SERIES = [
  { metric: '1st Shell', molA: 18, molB: 15 },
  { metric: 'H-Bonds', molA: 2.1, molB: 1.8 },
  { metric: 'RDF Peak', molA: 2.4, molB: 2.1 },
]

const PROJECT_ACTIVITY = [
  {
    id: 'act-3',
    title: 'Phase 2 Frontend Workspace Built',
    detail: '7-module scientific React UI wired to FastAPI registry endpoints.',
    tag: 'Current',
    done: true,
  },
  {
    id: 'act-2',
    title: 'Checkpoint 3d66481 · Multi-Molecule Registry',
    detail: '13 PubChem-verified molecules across 5 chemical categories in data/molecules.json.',
    tag: 'Completed',
    done: true,
  },
  {
    id: 'act-1',
    title: 'Checkpoint 778d30f · Initial Lab Snapshot',
    detail: 'Preserved 1-propanol.sdf & 2-propanol.sdf structures and FastAPI prototype.',
    tag: 'Completed',
    done: true,
  },
  {
    id: 'act-4',
    title: 'Phase 3 · OpenMM Hydration MD Simulations',
    detail: 'Scheduled next: solvate molecules in TIP3P water and extract real trajectories.',
    tag: 'Pending',
    done: false,
  },
]

export function DashboardPage() {
  const {
    backendStatus,
    health,
    molecules,
    categories,
    compareStatus,
    loading,
    error,
    lastSyncedAt,
    refresh,
  } = useLabData()

  const structureReadyCount = molecules.filter((m) => Boolean(m.structure_file)).length

  return (
    <div className="space-y-6 pb-8">
      <SectionHeader
        eyebrow="Research Command Center"
        title="Research Dashboard"
        description="Live overview of the Molecular Fingerprint Lab registry, active chemical categories, and analytical module previews."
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
                <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              }
            >
              Refresh API
            </Button>
          </>
        }
      />

      <BackendStatusBanner
        backendStatus={backendStatus}
        error={error}
        onRetry={refresh}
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
          hint="Alcohols, organic acids, pharmaceuticals, sugars, amino acids."
          icon={<Layers className="w-4 h-4" />}
          accent="teal"
        />
        <MetricCard
          label="3D Structure Files"
          value={backendStatus === 'online' ? structureReadyCount : '—'}
          unit="SDF files"
          hint="Existing 3D structures in simulation/ (1-propanol & 2-propanol)."
          icon={<FileCode2 className="w-4 h-4" />}
          accent="violet"
        />
        <MetricCard
          label="Completed MD Runs"
          value={0}
          unit="trajectories"
          hint="Simulations are intentionally deferred until Phase 3."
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
              <Button size="sm" variant="ghost" rightIcon={<ArrowRight className="w-3.5 h-3.5" />}>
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
          <div className="flex items-center justify-between">
            <h2 className="font-display text-lg font-semibold text-slate-100">
              Recent Research Activity
            </h2>
            <StatusBadge tone="info">Project Log</StatusBadge>
          </div>

          <div className="space-y-3">
            {PROJECT_ACTIVITY.map((item) => (
              <div
                key={item.id}
                className="flex items-start gap-3 p-3 rounded-xl bg-slate-900/50 border border-slate-800/80"
              >
                {item.done ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                ) : (
                  <Clock className="w-4 h-4 text-amber-300 shrink-0 mt-0.5" />
                )}
                <div className="space-y-1 min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="text-xs font-semibold text-slate-100">
                      {item.title}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-400 leading-relaxed">
                    {item.detail}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </GlassCard>
      </div>

      {/* Preview Visualizations (Explicitly Labelled Sample Data) */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <GlassCard className="p-5 space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 className="font-display text-base font-semibold text-slate-100">
                Hydration Analysis Preview — RDF g(r)
              </h2>
              <p className="text-xs text-slate-400">
                Illustrative radial distribution curve layout for future trajectory output.
              </p>
            </div>
            <SampleBadge />
          </div>

          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={SAMPLE_RDF_SERIES}>
                <defs>
                  <linearGradient id="dashRdfFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#22d3ee" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#22d3ee" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis
                  dataKey="r"
                  stroke="#94a3b8"
                  fontSize={11}
                  tickFormatter={(v: number) => `${v}Å`}
                />
                <YAxis stroke="#94a3b8" fontSize={11} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#091126',
                    borderColor: 'rgba(34,211,238,0.3)',
                    borderRadius: '10px',
                    fontSize: '12px',
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="g"
                  name="Sample g(r)"
                  stroke="#22d3ee"
                  strokeWidth={2}
                  fill="url(#dashRdfFill)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>

          <div className="flex justify-end">
            <Link to="/hydration">
              <Button size="sm" variant="secondary" rightIcon={<ArrowRight className="w-3.5 h-3.5" />}>
                Open Hydration Analysis
              </Button>
            </Link>
          </div>
        </GlassCard>

        <GlassCard className="p-5 space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 className="font-display text-base font-semibold text-slate-100">
                Molecular Comparison Preview
              </h2>
              <p className="text-xs text-slate-400">
                Live /compare status:{' '}
                <span className="font-mono-sci text-amber-300">
                  {compareStatus?.message ?? 'Awaiting simulation dataset'}
                </span>
              </p>
            </div>
            <SampleBadge />
          </div>

          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={SAMPLE_COMPARISON_SERIES}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis dataKey="metric" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#94a3b8" fontSize={11} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#091126',
                    borderColor: 'rgba(139,92,246,0.3)',
                    borderRadius: '10px',
                    fontSize: '12px',
                  }}
                />
                <Bar dataKey="molA" name="Sample Solute A" fill="#22d3ee" radius={[6, 6, 0, 0]} />
                <Bar dataKey="molB" name="Sample Solute B" fill="#8b5cf6" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="flex justify-end">
            <Link to="/compare">
              <Button size="sm" variant="secondary" rightIcon={<ArrowRight className="w-3.5 h-3.5" />}>
                Open Comparison Module
              </Button>
            </Link>
          </div>
        </GlassCard>
      </div>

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
            { to: '/simulations', label: 'Simulation Prep', icon: Activity },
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
