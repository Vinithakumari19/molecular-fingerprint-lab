import { Benchmark } from '../components/Benchmark'
import { useState } from 'react'
import {
  Activity,
  CheckCircle2,
  Clock,
  FileCode2,
  Lock,
  Settings2,
} from 'lucide-react'
import {
  Button,
  CategoryBadge,
  GlassCard,
  SectionHeader,
  StatusBadge,
} from '../components/ui'
import { useLabData } from '../context/LabDataContext'

export function SimulationWorkspacePage() {
  const { molecules, loading } = useLabData()

  const [selectedId, setSelectedId] = useState('1-propanol')
  const [waterModel, setWaterModel] = useState('TIP3P')
  const [temperatureK, setTemperatureK] = useState('298.15')
  const [boxPaddingNm, setBoxPaddingNm] = useState('1.4')
  const [durationNs, setDurationNs] = useState('3.0')

  const valid = [temperatureK, boxPaddingNm, durationNs].every(
    (v) => Number.isFinite(Number(v)) && Number(v) > 0,
  )
  const selectedMolecule =
    molecules.find((m) => m.id === selectedId) ?? molecules[0] ?? null

  return (
    <div className="space-y-6 pb-8">
      <SectionHeader
        eyebrow="Production records and protocol planner"
        title="Simulation Workspace"
        description="Configure explicit-solvent OpenMM molecular dynamics protocols for registered molecules. Execution runs separately in the scientific environment."
        actions={<StatusBadge tone="warning">Protocol planner</StatusBadge>}
      />

      <Benchmark mode="runs" />

      <div className="grid grid-cols-1 lg:grid-cols-[1.05fr_0.95fr] gap-5 items-start">
        {/* Molecule Selection & Protocol Form */}
        <GlassCard className="p-5 space-y-5">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-lg font-semibold text-slate-100 inline-flex items-center gap-2">
              <Settings2 className="w-4 h-4 text-cyan-400" />
              <span>MD Protocol Configuration</span>
            </h2>
            <StatusBadge tone="info">OpenMM</StatusBadge>
          </div>

          <div className="space-y-4">
            <div className="space-y-1.5">
              <label
                htmlFor="sim-molecule"
                className="block text-xs font-medium text-slate-300"
              >
                Target Molecule (from Live Registry)
              </label>
              <select
                id="sim-molecule"
                value={selectedMolecule?.id ?? ''}
                onChange={(e) => setSelectedId(e.target.value)}
                disabled={molecules.length === 0}
                className="w-full px-3 py-2.5 rounded-xl bg-slate-950/80 border border-slate-800 text-sm text-slate-100 focus:outline-none focus:border-cyan-400"
              >
                {molecules.length === 0 ? (
                  <option value="">
                    {loading ? 'Loading registry…' : 'Registry unavailable'}
                  </option>
                ) : (
                  molecules.map((mol) => (
                    <option key={mol.id} value={mol.id}>
                      {mol.name} ({mol.formula}) —{' '}
                      {mol.structure_file ? 'SDF Available' : 'SMILES Only'}
                    </option>
                  ))
                )}
              </select>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="space-y-1.5">
                <label
                  htmlFor="sim-water"
                  className="block text-xs font-medium text-slate-300"
                >
                  Explicit Water Model
                </label>
                <select
                  id="sim-water"
                  value={waterModel}
                  onChange={(e) => setWaterModel(e.target.value)}
                  className="w-full px-3 py-2.5 rounded-xl bg-slate-950/80 border border-slate-800 text-sm text-slate-100 focus:outline-none focus:border-cyan-400"
                >
                  <option value="TIP3P">TIP3P (Standard)</option>
                  <option value="TIP4P-Ew">TIP4P-Ew</option>
                  <option value="SPC/E">SPC/E</option>
                </select>
              </div>

              <div className="space-y-1.5">
                <label
                  htmlFor="sim-temp"
                  className="block text-xs font-medium text-slate-300"
                >
                  Temperature (K)
                </label>
                <input
                  id="sim-temp"
                  type="number"
                  min="0"
                  step="any"
                  value={temperatureK}
                  onChange={(e) => setTemperatureK(e.target.value)}
                  className="w-full px-3 py-2.5 rounded-xl bg-slate-950/80 border border-slate-800 font-mono-sci text-sm text-slate-100 focus:outline-none focus:border-cyan-400"
                />
              </div>

              <div className="space-y-1.5">
                <label
                  htmlFor="sim-box"
                  className="block text-xs font-medium text-slate-300"
                >
                  Solvent Box Padding (nm)
                </label>
                <input
                  id="sim-box"
                  type="number"
                  min="0"
                  step="any"
                  value={boxPaddingNm}
                  onChange={(e) => setBoxPaddingNm(e.target.value)}
                  className="w-full px-3 py-2.5 rounded-xl bg-slate-950/80 border border-slate-800 font-mono-sci text-sm text-slate-100 focus:outline-none focus:border-cyan-400"
                />
              </div>

              <div className="space-y-1.5">
                <label
                  htmlFor="sim-duration"
                  className="block text-xs font-medium text-slate-300"
                >
                  Production Duration (ns)
                </label>
                <input
                  id="sim-duration"
                  type="number"
                  min="0"
                  step="any"
                  value={durationNs}
                  onChange={(e) => setDurationNs(e.target.value)}
                  className="w-full px-3 py-2.5 rounded-xl bg-slate-950/80 border border-slate-800 font-mono-sci text-sm text-slate-100 focus:outline-none focus:border-cyan-400"
                />
              </div>
            </div>
          </div>

          <div className="pt-2 border-t border-slate-800/80 flex flex-wrap items-center justify-between gap-3">
            <span className="text-xs text-slate-400">
              Planner changes do not modify completed simulations.
            </span>
            <Button disabled leftIcon={<Lock className="w-3.5 h-3.5" />}>
              Offline execution
            </Button>
          </div>
        </GlassCard>

        {/* Readiness Checklist & Summary */}
        <div className="space-y-4">
          <GlassCard variant="elevated" className="p-5 space-y-4">
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-display text-base font-semibold text-slate-100 inline-flex items-center gap-2">
                <Activity className="w-4 h-4 text-teal-300" />
                <span>Selected Solute Readiness</span>
              </h2>
              {selectedMolecule && (
                <CategoryBadge categoryId={selectedMolecule.category} />
              )}
            </div>

            {selectedMolecule ? (
              <div className="space-y-3 text-xs">
                <div className="rounded-xl bg-slate-950/60 border border-slate-800 p-3.5 space-y-1">
                  <div className="text-sm font-semibold text-slate-100">
                    {selectedMolecule.name}{' '}
                    <span className="font-mono-sci text-cyan-300">
                      ({selectedMolecule.formula})
                    </span>
                  </div>
                  <div className="font-mono-sci text-slate-400">
                    SMILES: {selectedMolecule.smiles}
                  </div>
                </div>

                <div className="space-y-2">
                  <div className="flex items-center gap-2.5 p-2.5 rounded-xl bg-slate-900/50 border border-slate-800">
                    <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                    <span className="text-slate-200">
                      Registered in FastAPI molecule catalogue
                    </span>
                  </div>
                  <div className="flex items-center gap-2.5 p-2.5 rounded-xl bg-slate-900/50 border border-slate-800">
                    {selectedMolecule.structure_file ? (
                      <>
                        <FileCode2 className="w-4 h-4 text-teal-300 shrink-0" />
                        <span className="text-slate-200">
                          3D SDF file ready:{' '}
                          <code className="font-mono-sci text-cyan-300">
                            {selectedMolecule.structure_file}
                          </code>
                        </span>
                      </>
                    ) : (
                      <>
                        <Clock className="w-4 h-4 text-amber-300 shrink-0" />
                        <span className="text-slate-300">
                          Needs 3D conformer generation from SMILES
                        </span>
                      </>
                    )}
                  </div>
                  <div className="flex items-center gap-2.5 p-2.5 rounded-xl bg-slate-900/50 border border-slate-800">
                    <Clock className="w-4 h-4 text-amber-300 shrink-0" />
                    <span className="text-slate-300">
                      {!valid ? (
                        <span role="alert">
                          Enter positive values for temperature, padding and
                          duration.
                        </span>
                      ) : (
                        <>
                          Planned configuration · {waterModel} · {temperatureK}{' '}
                          K · {boxPaddingNm} nm padding · {durationNs} ns
                        </>
                      )}
                    </span>
                  </div>
                </div>
              </div>
            ) : (
              <div className="text-xs text-slate-400">
                Start the FastAPI backend to inspect molecule readiness.
              </div>
            )}
          </GlassCard>
        </div>
      </div>
    </div>
  )
}
