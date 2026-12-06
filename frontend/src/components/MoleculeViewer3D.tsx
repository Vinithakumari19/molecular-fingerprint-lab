import { Box, FileCode2, Info, Layers } from 'lucide-react'
import type { MoleculeRecord } from '../types/chemistry'
import { GlassCard, StatusBadge } from './ui'

interface MoleculeViewer3DProps {
  molecule: MoleculeRecord | null
  coordinatesText?: string | null
}

/**
 * Interactive 3D molecular viewer slot prepared for 3Dmol.js integration.
 * Until an API endpoint serves actual 3D coordinates (.sdf / .pdb) or MD trajectories,
 * this component renders an explicit placeholder without inventing atomic positions.
 */
export function MoleculeViewer3D({
  molecule,
  coordinatesText = null,
}: MoleculeViewer3DProps) {
  const hasCoordinates = Boolean(coordinatesText && coordinatesText.trim().length > 0)

  return (
    <GlassCard className="overflow-hidden border border-cyan-400/20">
      <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 border-b border-slate-800/80 bg-slate-950/40">
        <div className="flex items-center gap-2 text-xs font-mono-sci text-slate-300">
          <Box className="w-4 h-4 text-cyan-400" />
          <span>3D Structure &amp; Hydration Viewport</span>
        </div>
        <StatusBadge tone={hasCoordinates ? 'online' : 'warning'}>
          {hasCoordinates ? 'Coordinates Loaded' : '3Dmol.js Ready · Placeholder'}
        </StatusBadge>
      </div>

      <div className="relative min-h-[260px] flex flex-col items-center justify-center p-6 text-center bg-[radial-gradient(circle_at_center,rgba(34,211,238,0.08),transparent_65%)]">
        {/* Subtle geometric orbital frame — purely UI scaffolding, not molecular coordinates */}
        <div className="w-24 h-24 rounded-full border border-dashed border-cyan-400/30 flex items-center justify-center mb-4 relative">
          <div className="w-14 h-14 rounded-full border border-violet-400/30 flex items-center justify-center">
            <Layers className="w-6 h-6 text-cyan-300/80" />
          </div>
        </div>

        {molecule ? (
          <div className="space-y-2 max-w-md">
            <h3 className="font-display text-base font-semibold text-slate-100">
              {molecule.name}{' '}
              <span className="font-mono-sci text-xs text-cyan-300">
                ({molecule.formula})
              </span>
            </h3>

            {molecule.structure_file ? (
              <p className="text-xs text-slate-300 leading-relaxed">
                3D structure file registered at{' '}
                <code className="px-1.5 py-0.5 rounded bg-slate-800/90 text-cyan-300 font-mono-sci">
                  {molecule.structure_file}
                </code>
                . Live coordinate streaming will activate once a backend structure
                endpoint is connected.
              </p>
            ) : (
              <p className="text-xs text-slate-400 leading-relaxed">
                No 3D coordinate file (.sdf / .pdb) or solvated trajectory has been
                generated for this molecule yet. Canonical SMILES is available for
                Phase 3 conformer generation.
              </p>
            )}

            <div className="pt-2 flex flex-wrap items-center justify-center gap-2 text-[11px] font-mono-sci text-slate-400">
              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-900/80 border border-slate-800">
                <FileCode2 className="w-3.5 h-3.5 text-teal-400" />
                SMILES: {molecule.smiles}
              </span>
            </div>
          </div>
        ) : (
          <div className="space-y-1.5 max-w-sm">
            <p className="text-sm font-medium text-slate-200">
              Select a molecule to inspect its 3D viewport status
            </p>
            <p className="text-xs text-slate-400">
              Interactive 3Dmol.js rendering will appear here once 3D structure
              coordinates are available.
            </p>
          </div>
        )}

        <div className="mt-5 inline-flex items-center gap-1.5 text-[11px] text-slate-400 bg-slate-900/70 border border-slate-800 rounded-lg px-3 py-1.5">
          <Info className="w-3.5 h-3.5 text-cyan-400 shrink-0" />
          <span>
            Placeholder only — no synthetic coordinates or uncomputed water shells are
            displayed.
          </span>
        </div>
      </div>
    </GlassCard>
  )
}
