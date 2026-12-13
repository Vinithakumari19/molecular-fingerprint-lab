import { Benchmark, useBenchmark } from '../components/Benchmark'
import { useMemo, useState } from 'react'
import { Check, GitCompare, Info } from 'lucide-react'

import { BackendStatusBanner } from '../components/BackendStatusBanner'
import {
  Button,
  CategoryBadge,
  GlassCard,
  SectionHeader,
  StatusBadge,
} from '../components/ui'
import { useLabData } from '../context/LabDataContext'

export function ComparisonPage() {
  const { data: benchmark } = useBenchmark()
  const { backendStatus, molecules, compareStatus, error, refresh } =
    useLabData()

  const [selectedIds, setSelectedIds] = useState<string[]>([
    '1-propanol',
    '2-propanol',
  ])

  function toggleMolecule(id: string) {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id],
    )
  }

  const selectedMolecules = useMemo(
    () => molecules.filter((m) => selectedIds.includes(m.id)),
    [molecules, selectedIds],
  )

  return (
    <div className="space-y-6 pb-8">
      <SectionHeader
        eyebrow="Multi-Molecule Workspace · GET /compare"
        title="Molecular Comparison"
        description="Select multiple molecules or isomer pairs to inspect structural metadata side-by-side and prepare hydration fingerprint comparisons."
        actions={
          <StatusBadge
            tone={compareStatus?.status === 'success' ? 'online' : 'warning'}
          >
            {compareStatus?.status === 'success'
              ? 'Hydration Data Loaded'
              : 'Simulation Data Not Available'}
          </StatusBadge>
        }
      />

      <BackendStatusBanner
        backendStatus={backendStatus}
        error={error}
        onRetry={refresh}
      />

      {/* Preset Isomer Pairs + Multi-Select Chips */}
      <GlassCard className="p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-base font-semibold text-slate-100">
              Select Molecules to Compare ({selectedMolecules.length} selected)
            </h2>
            <p className="text-xs text-slate-400">
              Pick two or more molecules from the live FastAPI registry.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button
              size="sm"
              variant="secondary"
              onClick={() => setSelectedIds(['1-propanol', '2-propanol'])}
            >
              C₃H₈O Isomers
            </Button>
            <Button
              size="sm"
              variant="secondary"
              onClick={() => setSelectedIds(['glucose', 'fructose'])}
            >
              C₆H₁₂O₆ Isomers
            </Button>
            <Button
              size="sm"
              variant="secondary"
              onClick={() =>
                setSelectedIds(['aspirin', 'caffeine', 'paracetamol'])
              }
            >
              Pharmaceuticals
            </Button>
          </div>
        </div>

        {molecules.length === 0 ? (
          <div className="text-xs text-slate-400 py-3">
            Connect to the FastAPI backend to load selectable molecules.
          </div>
        ) : (
          <div className="flex flex-wrap gap-2">
            {molecules.map((mol) => {
              const active = selectedIds.includes(mol.id)
              return (
                <button
                  key={mol.id}
                  type="button"
                  onClick={() => toggleMolecule(mol.id)}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium border transition cursor-pointer ${
                    active
                      ? 'bg-cyan-500/20 text-cyan-200 border-cyan-400/45'
                      : 'bg-slate-900/60 text-slate-400 border-slate-800 hover:text-slate-200'
                  }`}
                >
                  {active && <Check className="w-3.5 h-3.5 text-cyan-300" />}
                  <span>{mol.name}</span>
                  <span className="font-mono-sci text-[10px] opacity-75">
                    {mol.formula}
                  </span>
                </button>
              )
            })}
          </div>
        )}
      </GlassCard>

      {/* Live /compare Backend Status */}
      <GlassCard className="p-4 border border-cyan-400/20 flex items-start gap-3">
        <Info className="w-4 h-4 text-cyan-300 shrink-0 mt-0.5" />
        <div className="space-y-1 text-xs">
          <div className="font-semibold text-slate-100">
            Live Backend Hydration Comparison Status (
            <code className="font-mono-sci text-cyan-300">GET /compare</code>)
          </div>
          <p className="text-slate-400 leading-relaxed">
            Backend response:{' '}
            <code className="px-1.5 py-0.5 rounded bg-slate-900 text-amber-300 font-mono-sci">
              {compareStatus
                ? `${compareStatus.status}: ${compareStatus.message ?? 'Ready'}`
                : 'Backend offline or not yet queried'}
            </code>
            . Results require validated rows in{' '}
            <code className="font-mono-sci text-slate-300">
              data/hydration_features.csv
            </code>{' '}
            .
          </p>
        </div>
      </GlassCard>

      {/* Real Side-by-Side Registry Metadata Table */}
      <GlassCard className="p-5 space-y-4 overflow-x-auto">
        <div className="flex items-center justify-between gap-2">
          <h2 className="font-display text-base font-semibold text-slate-100 inline-flex items-center gap-2">
            <GitCompare className="w-4 h-4 text-cyan-400" />
            <span>Verified Structural &amp; Registry Comparison</span>
          </h2>
          <StatusBadge tone="online">Live Registry Metadata</StatusBadge>
        </div>

        {selectedMolecules.length < 2 ? (
          <div className="py-6 text-center text-xs text-slate-400">
            Select at least two molecules above to compare their properties side
            by side.
          </div>
        ) : (
          <table className="w-full text-left text-xs border-collapse min-w-[540px]">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400 font-mono-sci">
                <th className="py-2.5 pr-4">Molecule</th>
                <th className="py-2.5 px-3">Category</th>
                <th className="py-2.5 px-3">Formula</th>
                <th className="py-2.5 px-3">MW (g/mol)</th>
                <th className="py-2.5 px-3">Hydration Results</th>
                <th className="py-2.5 pl-3">Canonical SMILES</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {selectedMolecules.map((mol) => (
                <tr key={mol.id} className="hover:bg-white/[0.02]">
                  <td className="py-3 pr-4 font-semibold text-slate-100">
                    {mol.name}
                  </td>
                  <td className="py-3 px-3">
                    <CategoryBadge categoryId={mol.category} />
                  </td>
                  <td className="py-3 px-3 font-mono-sci text-cyan-300">
                    {mol.formula}
                  </td>
                  <td className="py-3 px-3 font-mono-sci text-teal-300">
                    {mol.molecular_weight.toFixed(2)}
                  </td>
                  <td className="py-3 px-3 font-mono-sci text-amber-300">
                    {benchmark?.stats[mol.id] ? '3 runs' : 'Unavailable'}
                  </td>
                  <td className="py-3 pl-3 font-mono-sci text-slate-300">
                    {mol.smiles}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </GlassCard>

      <Benchmark ids={selectedIds} />
    </div>
  )
}
