import { useState } from 'react'
import { Compass, Droplets, Flame, Info, Waves } from 'lucide-react'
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
  CategoryBadge,
  GlassCard,
  MetricCard,
  SampleBadge,
  SectionHeader,
  StatusBadge,
} from '../components/ui'
import { useLabData } from '../context/LabDataContext'

// Illustrative preview series only — never presented as computed MD output.
const SAMPLE_RDF_CURVE = [
  { r: 1.8, polar: 0.0, nonpolar: 0.0 },
  { r: 2.3, polar: 0.28, nonpolar: 0.04 },
  { r: 2.75, polar: 2.48, nonpolar: 0.35 },
  { r: 3.2, polar: 1.08, nonpolar: 1.12 },
  { r: 3.7, polar: 0.72, nonpolar: 1.46 },
  { r: 4.3, polar: 1.21, nonpolar: 1.18 },
  { r: 5.0, polar: 0.94, nonpolar: 0.96 },
  { r: 6.0, polar: 1.01, nonpolar: 1.0 },
]

const SAMPLE_SHELL_OCCUPANCY = [
  { shell: '1st Shell (0–3.5 Å)', waters: 16 },
  { shell: '2nd Shell (3.5–5.5 Å)', waters: 38 },
  { shell: 'Bulk Transition', waters: 64 },
]

export function HydrationAnalysisPage() {
  const { backendStatus, molecules, error, refresh } = useLabData()
  const [selectedId, setSelectedId] = useState<string>('1-propanol')

  const activeMolecule =
    molecules.find((m) => m.id === selectedId) ?? molecules[0] ?? null

  return (
    <div className="space-y-6 pb-8">
      <SectionHeader
        eyebrow="Phase 3 Analysis Interface · Preview Mode"
        title="Hydration Fingerprint Analysis"
        description="Workspace for analyzing radial distribution functions g(r), hydration shells, solute–water hydrogen bonding, and solvent orientation."
        actions={
          <StatusBadge tone="warning">
            Real Simulation Data Not Yet Available
          </StatusBadge>
        }
      />

      <BackendStatusBanner
        backendStatus={backendStatus}
        error={error}
        onRetry={refresh}
      />

      {/* Honest Data Availability Notice + Molecule Selector */}
      <GlassCard className="p-4 sm:p-5 border border-amber-400/25 bg-amber-950/15 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="flex items-start gap-3">
          <Info className="w-5 h-5 text-amber-300 shrink-0 mt-0.5" />
          <div className="space-y-1">
            <div className="text-sm font-medium text-amber-100">
              Awaiting OpenMM Molecular Dynamics Trajectories
            </div>
            <p className="text-xs text-amber-200/80 leading-relaxed max-w-2xl">
              No MD trajectories have been executed yet. All metric cards below show{' '}
              <span className="font-mono-sci">Pending</span> state, and the charts
              display illustrative sample curves only.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2.5 shrink-0">
          <label
            htmlFor="hydration-mol-select"
            className="text-xs font-mono-sci text-slate-300"
          >
            Target Solute:
          </label>
          <select
            id="hydration-mol-select"
            value={activeMolecule?.id ?? ''}
            onChange={(e) => setSelectedId(e.target.value)}
            disabled={molecules.length === 0}
            className="px-3 py-2 rounded-xl bg-slate-950/80 border border-slate-700 text-xs text-slate-100 focus:outline-none focus:border-cyan-400"
          >
            {molecules.length === 0 ? (
              <option value="">Backend Offline</option>
            ) : (
              molecules.map((mol) => (
                <option key={mol.id} value={mol.id}>
                  {mol.name} ({mol.formula})
                </option>
              ))
            )}
          </select>
        </div>
      </GlassCard>

      {activeMolecule && (
        <GlassCard className="p-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="font-display text-base font-semibold text-slate-100">
              {activeMolecule.name}
            </span>
            <CategoryBadge categoryId={activeMolecule.category} />
            <span className="font-mono-sci text-xs text-cyan-300">
              {activeMolecule.formula} · {activeMolecule.molecular_weight.toFixed(2)} g/mol
            </span>
          </div>
          <span className="font-mono-sci text-xs text-slate-400">
            SMILES: {activeMolecule.smiles}
          </span>
        </GlassCard>
      )}

      {/* 4 Observable Metrics (Strictly Pending — Zero Fabricated Numbers) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <MetricCard
          label="1st Shell Water Count"
          value="Pending"
          hint="Mean water molecules within r ≤ 3.5 Å of solute heavy atoms."
          icon={<Droplets className="w-4 h-4" />}
          accent="cyan"
        />
        <MetricCard
          label="First RDF Peak g(r)"
          value="Pending"
          hint="Peak height & position (Å) around polar donor/acceptor sites."
          icon={<Waves className="w-4 h-4" />}
          accent="teal"
        />
        <MetricCard
          label="Solute–Water H-Bonds"
          value="Pending"
          hint="Donor/acceptor count (r_DA ≤ 3.5 Å, angle ≥ 150°) & lifetime."
          icon={<Flame className="w-4 h-4" />}
          accent="violet"
        />
        <MetricCard
          label="Water Orientation ⟨cos θ⟩"
          value="Pending"
          hint="Dipole ordering & tetrahedrality index q in the 1st hydration shell."
          icon={<Compass className="w-4 h-4" />}
          accent="amber"
        />
      </div>

      {/* Illustrative Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <GlassCard className="p-5 space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 className="font-display text-base font-semibold text-slate-100">
                Radial Distribution Function g(r)
              </h2>
              <p className="text-xs text-slate-400">
                Polar (-OH / carbonyl) vs. nonpolar alkyl hydration shell density.
              </p>
            </div>
            <SampleBadge />
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={SAMPLE_RDF_CURVE}>
                <defs>
                  <linearGradient id="polarGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#22d3ee" stopOpacity={0.32} />
                    <stop offset="95%" stopColor="#22d3ee" stopOpacity={0} />
                  </linearGradient>
                  <linearGradient id="nonpolarGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#8b5cf6" stopOpacity={0.28} />
                    <stop offset="95%" stopColor="#8b5cf6" stopOpacity={0} />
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
                  dataKey="polar"
                  name="Sample Polar g(r)"
                  stroke="#22d3ee"
                  strokeWidth={2}
                  fill="url(#polarGrad)"
                />
                <Area
                  type="monotone"
                  dataKey="nonpolar"
                  name="Sample Nonpolar g(r)"
                  stroke="#8b5cf6"
                  strokeWidth={2}
                  fill="url(#nonpolarGrad)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        <GlassCard className="p-5 space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 className="font-display text-base font-semibold text-slate-100">
                Hydration Shell Occupancy Profile
              </h2>
              <p className="text-xs text-slate-400">
                Planned water-count breakdown across radial distance shells.
              </p>
            </div>
            <SampleBadge />
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={SAMPLE_SHELL_OCCUPANCY}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis dataKey="shell" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#94a3b8" fontSize={11} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#091126',
                    borderColor: 'rgba(20,184,166,0.3)',
                    borderRadius: '10px',
                    fontSize: '12px',
                  }}
                />
                <Bar
                  dataKey="waters"
                  name="Sample Water Count"
                  fill="#14b8a6"
                  radius={[8, 8, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>
      </div>
    </div>
  )
}
