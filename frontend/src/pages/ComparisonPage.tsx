import { Benchmark } from '../components/Benchmark'
import { useComparison, comparisonKeys } from '../api/useComparison'
import { labels } from '../api/publication'
import { useMemo, useState } from 'react'
import { Check, GitCompare, Info } from 'lucide-react'

import {
  Button,
  CategoryBadge,
  GlassCard,
  SectionHeader,
  StatusBadge,
} from '../components/ui'
import { useLabData } from '../context/LabDataContext'

export function ComparisonPage() {
  const {
    molecules,
    benchmark,
    lastSyncedAt,
    refresh,
    loading,
    backendStatus,
  } = useLabData()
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

  const ids = selectedMolecules.map((m) => m.id)
  const comparison = useComparison(ids, lastSyncedAt)
  const pair = ids.length === 2
  const aligned =
    benchmark &&
    comparison?.status === 'success' &&
    ids.every((m) =>
      comparisonKeys.every((k) => {
        const mean = benchmark.stats[m]?.[k]?.mean
        const value = comparison.comparison?.[k]?.[m]
        return (
          Number.isFinite(mean) &&
          value !== undefined &&
          Math.abs(mean - value) < 1e-8
        )
      }),
    )
  const conflict =
    comparison?.status === 'success' && !!benchmark?.runs.length && !aligned
  const success = comparison?.status === 'success' && !!aligned
  const message = loading
    ? 'Loading registry…'
    : backendStatus === 'offline'
      ? 'Registry unavailable'
      : !pair
        ? 'Select exactly two molecules for hydration. You can compare more structures below.'
        : !comparison
          ? 'Loading comparison…'
          : comparison.status === 'success' && !benchmark
            ? 'Checking production results…'
            : comparison.status === 'success' && !benchmark?.runs.length
              ? 'The matching publication is unavailable.'
              : conflict
                ? 'The CSV means and benchmark disagree. Refresh after updating both files.'
                : (comparison.message ??
                  (success
                    ? 'Mean values across all required production seeds.'
                    : 'No matching results.'))
  return (
    <div className="space-y-6 pb-8">
      <SectionHeader
        eyebrow="Multi-Molecule Workspace · GET /compare"
        title="Molecular Comparison"
        description="Compare structures side by side. Select a pair with measured results to compare hydration fingerprints."
        actions={
          <StatusBadge tone={success ? 'online' : 'warning'}>
            {success
              ? 'Hydration Data Loaded'
              : 'Hydration pending or unavailable'}
          </StatusBadge>
        }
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
                  aria-pressed={active}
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

      <section className="lab-card">
        <div className="flex items-center gap-2">
          <Info className="w-4 h-4 text-cyan-300" />
          <h2>Pair comparison</h2>
        </div>
        <p
          role={comparison?.status === 'error' || conflict ? 'alert' : 'status'}
        >
          {message}
        </p>
        {(conflict || comparison?.status === 'error') && (
          <button className="lab-action" onClick={refresh}>
            Retry comparison
          </button>
        )}
        {success && (
          <div className="overflow-auto">
            <table className="stacked w-full text-left whitespace-nowrap">
              <thead>
                <tr>
                  <th>Trajectory mean</th>
                  {ids.map((id) => (
                    <th key={id}>{id}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {comparisonKeys.map((k) => (
                  <tr className="border-t border-slate-800" key={k}>
                    <td className="py-2 pr-4">{labels[k]}</td>
                    {ids.map((id) => (
                      <td
                        key={id}
                        data-label={id}
                        className="pr-3 text-cyan-200 font-mono-sci"
                      >
                        {comparison.comparison?.[k][id].toFixed(4)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Real Side-by-Side Registry Metadata Table */}
      <GlassCard className="p-5 space-y-4 overflow-x-auto">
        <div className="flex items-center justify-between gap-2">
          <h2 className="font-display text-base font-semibold text-slate-100 inline-flex items-center gap-2">
            <GitCompare className="w-4 h-4 text-cyan-400" />
            <span>Verified Structural &amp; Registry Comparison</span>
          </h2>
          {backendStatus === 'online' && (
            <StatusBadge tone="online">Live Registry Metadata</StatusBadge>
          )}
        </div>

        {selectedMolecules.length < 2 ? (
          <div className="py-6 text-center text-xs text-slate-400">
            Select at least two molecules above to compare their properties side
            by side.
          </div>
        ) : (
          <table className="stacked w-full text-left text-xs border-collapse min-w-[540px]">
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
                  <td
                    data-label=""
                    className="py-3 pr-4 font-semibold text-slate-100"
                  >
                    {mol.name}
                  </td>
                  <td data-label="Category" className="py-3 px-3">
                    <CategoryBadge categoryId={mol.category} />
                  </td>
                  <td
                    data-label="Formula"
                    className="py-3 px-3 font-mono-sci text-cyan-300"
                  >
                    {mol.formula}
                  </td>
                  <td
                    data-label="MW (g/mol)"
                    className="py-3 px-3 font-mono-sci text-teal-300"
                  >
                    {mol.molecular_weight.toFixed(2)}
                  </td>
                  <td
                    data-label="Hydration results"
                    className="py-3 px-3 font-mono-sci text-amber-300"
                  >
                    {benchmark?.stats[mol.id]
                      ? benchmark.runs.filter((r) => r.molecule === mol.id)
                          .length + ' runs'
                      : 'Unavailable'}
                  </td>
                  <td
                    data-label="Canonical SMILES"
                    className="py-3 pl-3 font-mono-sci text-slate-300"
                  >
                    {mol.smiles}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </GlassCard>

      {comparison?.status === 'success' && !conflict && <Benchmark ids={ids} />}
    </div>
  )
}
