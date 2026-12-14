import { useEffect, useMemo, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  Atom,
  Check,
  Copy,
  ExternalLink,
  FileCode2,
  FlaskConical,
  Search,
  X,
} from 'lucide-react'
import { MoleculeViewer3D } from '../components/MoleculeViewer3D'
import {
  Button,
  CategoryBadge,
  GlassCard,
  SectionHeader,
  StatusBadge,
} from '../components/ui'
import { useLabData } from '../context/LabDataContext'

export function MoleculeExplorerPage() {
  const { backendStatus, molecules, categories, loading } = useLabData()
  const [searchParams, setSearchParams] = useSearchParams()

  const activeCategory = searchParams.get('category') ?? 'all'
  const [searchText, setSearchText] = useState('')
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [copiedSmiles, setCopiedSmiles] = useState(false)

  const filteredMolecules = useMemo(() => {
    const q = searchText.trim().toLowerCase()
    return molecules.filter((mol) => {
      if (activeCategory !== 'all' && mol.category !== activeCategory) {
        return false
      }
      if (!q) return true
      return (
        mol.id.toLowerCase().includes(q) ||
        mol.name.toLowerCase().includes(q) ||
        mol.formula.toLowerCase().includes(q) ||
        mol.smiles.toLowerCase().includes(q) ||
        mol.description.toLowerCase().includes(q)
      )
    })
  }, [molecules, activeCategory, searchText])

  useEffect(() => {
    if (filteredMolecules.length === 0) {
      setSelectedId(null)
      return
    }
    const stillVisible = filteredMolecules.some((m) => m.id === selectedId)
    if (!stillVisible) {
      setSelectedId(filteredMolecules[0].id)
    }
  }, [filteredMolecules, selectedId])

  const selectedMolecule = useMemo(
    () => filteredMolecules.find((m) => m.id === selectedId) ?? null,
    [filteredMolecules, selectedId],
  )

  const details = useRef<HTMLElement>(null)
  useEffect(() => {
    if (details.current) details.current.scrollTop = 0
  }, [selectedMolecule?.id])

  const categoryLabelMap = useMemo(() => {
    const map: Record<string, string> = {}
    for (const cat of categories) {
      map[cat.id] = cat.name
    }
    return map
  }, [categories])

  function handleCategoryChange(catId: string) {
    if (catId === 'all') {
      searchParams.delete('category')
      setSearchParams(searchParams)
    } else {
      setSearchParams({ category: catId })
    }
  }

  async function handleCopySmiles(smiles: string) {
    try {
      await navigator.clipboard.writeText(smiles)
      setCopiedSmiles(true)
      setTimeout(() => setCopiedSmiles(false), 1800)
    } catch {
      // Clipboard API unavailable in restricted contexts
    }
  }

  return (
    // Reserve the AppShell header (3.5rem + border) and both 2rem main paddings.
    <div className="space-y-6 pb-8 lg:flex lg:h-[calc(100dvh-7.5rem-1px)] lg:min-h-96 lg:flex-col lg:pb-0">
      <SectionHeader
        eyebrow="Live Registry · GET /molecules"
        title="Molecule Explorer"
        description="Browse, search, and inspect the registered molecules directly from the FastAPI backend registry."
        actions={
          <StatusBadge
            tone={backendStatus === 'online' ? 'online' : 'warning'}
            pulse={backendStatus === 'online'}
          >
            {backendStatus === 'online'
              ? `${filteredMolecules.length} of ${molecules.length} Shown`
              : loading
                ? 'Loading registry…'
                : 'Registry Offline'}
          </StatusBadge>
        }
      />

      <div className="grid grid-cols-1 gap-5 lg:min-h-0 lg:flex-1 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,0.95fr)] lg:grid-rows-1">
        <section
          aria-label="Molecule selection"
          className="min-w-0 space-y-5 lg:overflow-y-auto lg:overscroll-contain lg:pr-2"
        >
          {/* Search & Category Controls */}
          <GlassCard className="p-4 space-y-4">
            <div className="flex flex-col sm:flex-row gap-3">
              <div className="relative flex-1">
                <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={searchText}
                  onChange={(e) => setSearchText(e.target.value)}
                  placeholder="Search by name, formula (C3H8O), SMILES, or description..."
                  aria-label="Search molecules"
                  className="w-full pl-10 pr-9 py-2.5 rounded-xl bg-slate-950/70 border border-slate-800 text-sm text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-cyan-400/60"
                />
                {searchText && (
                  <button
                    type="button"
                    onClick={() => setSearchText('')}
                    aria-label="Clear search"
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-200"
                  >
                    <X className="w-4 h-4" />
                  </button>
                )}
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => handleCategoryChange('all')}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition cursor-pointer ${
                  activeCategory === 'all'
                    ? 'bg-cyan-500/20 text-cyan-200 border-cyan-400/40'
                    : 'bg-slate-900/60 text-slate-400 border-slate-800 hover:text-slate-200'
                }`}
              >
                All ({molecules.length})
              </button>
              {categories.map((cat) => (
                <button
                  key={cat.id}
                  type="button"
                  onClick={() => handleCategoryChange(cat.id)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition cursor-pointer ${
                    activeCategory === cat.id
                      ? 'bg-cyan-500/20 text-cyan-200 border-cyan-400/40'
                      : 'bg-slate-900/60 text-slate-400 border-slate-800 hover:text-slate-200'
                  }`}
                >
                  {cat.name} ({cat.molecule_count})
                </button>
              ))}
            </div>
          </GlassCard>

          {loading ? (
            <div className="h-96 rounded-2xl bg-slate-900/50 animate-pulse border border-slate-800" />
          ) : filteredMolecules.length === 0 ? (
            <GlassCard className="p-10 text-center space-y-3">
              <Atom className="w-8 h-8 text-slate-500 mx-auto" />
              <div className="text-sm font-medium text-slate-200">
                {backendStatus === 'offline'
                  ? 'No molecules loaded while FastAPI backend is offline'
                  : 'No molecules match your search or category filter'}
              </div>
              {(searchText || activeCategory !== 'all') && (
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => {
                    setSearchText('')
                    handleCategoryChange('all')
                  }}
                >
                  Reset Filters
                </Button>
              )}
            </GlassCard>
          ) : (
            <div className="grid max-h-[45dvh] grid-cols-1 gap-3 overflow-y-auto sm:grid-cols-2 lg:max-h-none lg:grid-cols-1 lg:overflow-visible xl:grid-cols-2">
              {filteredMolecules.map((mol) => {
                const isSelected = mol.id === selectedMolecule?.id
                return (
                  <button
                    key={mol.id}
                    type="button"
                    aria-pressed={isSelected}
                    onClick={() => setSelectedId(mol.id)}
                    className={`text-left p-4 rounded-2xl border transition-all cursor-pointer ${
                      isSelected
                        ? 'glass-panel-elevated border-cyan-400/45'
                        : 'glass-panel hover:border-cyan-400/25'
                    }`}
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2 mb-2">
                      <div className="min-w-0">
                        <div className="font-display text-base font-semibold text-slate-50 truncate">
                          {mol.name}
                        </div>
                        <div className="font-mono-sci text-xs text-cyan-300">
                          {mol.formula} · {mol.molecular_weight.toFixed(2)} g/mol
                        </div>
                      </div>
                      <CategoryBadge
                        categoryId={mol.category}
                        label={categoryLabelMap[mol.category]}
                      />
                    </div>
                    <p className="text-xs text-slate-400 line-clamp-2 leading-relaxed">
                      {mol.description}
                    </p>
                    <div className="mt-3 pt-2.5 border-t border-slate-800/80 flex items-center justify-between text-[11px] font-mono-sci text-slate-400">
                      <span className="truncate">ID: {mol.id}</span>
                      {mol.structure_file && (
                        <span className="text-teal-300 shrink-0">SDF Ready</span>
                      )}
                    </div>
                  </button>
                )
              })}
            </div>
          )}
        </section>

        {loading ? (
          <div className="h-96 rounded-2xl bg-slate-900/50 animate-pulse border border-slate-800" />
        ) : selectedMolecule && (
          <section
            ref={details}
            aria-label="Molecular details"
            className="min-w-0 space-y-4 lg:overflow-y-auto lg:overscroll-contain lg:pr-2"
          >
            <MoleculeViewer3D molecule={selectedMolecule} />
            <GlassCard variant="elevated" className="p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <h2 className="font-display text-2xl font-bold text-slate-50">
                      {selectedMolecule.name}
                    </h2>
                    <CategoryBadge
                      categoryId={selectedMolecule.category}
                      label={categoryLabelMap[selectedMolecule.category]}
                    />
                  </div>
                  <div className="text-xs font-mono-sci text-slate-400">
                    Registry ID: {selectedMolecule.id}
                  </div>
                </div>
                {selectedMolecule.isomer_group && (
                  <StatusBadge tone="violet">
                    Isomer Group: {selectedMolecule.isomer_group}
                  </StatusBadge>
                )}
              </div>

              <p className="text-sm text-slate-300 leading-relaxed">
                {selectedMolecule.description}
              </p>

              <div className="grid grid-cols-2 gap-3 text-xs [overflow-wrap:anywhere]">
                <div className="rounded-xl bg-slate-950/60 border border-slate-800 p-3">
                  <div className="text-slate-400 mb-1">Molecular Formula</div>
                  <div className="font-mono-sci text-base font-semibold text-cyan-300">
                    {selectedMolecule.formula}
                  </div>
                </div>
                <div className="rounded-xl bg-slate-950/60 border border-slate-800 p-3">
                  <div className="text-slate-400 mb-1">Molecular Weight</div>
                  <div className="font-mono-sci text-base font-semibold text-teal-300">
                    {selectedMolecule.molecular_weight.toFixed(2)} g/mol
                  </div>
                </div>
              </div>

              <div className="rounded-xl bg-slate-950/60 border border-slate-800 p-3 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs text-slate-400 inline-flex items-center gap-1.5">
                    <FlaskConical className="w-3.5 h-3.5 text-cyan-400" />
                    Canonical SMILES
                  </span>
                  <button
                    type="button"
                    onClick={() => handleCopySmiles(selectedMolecule.smiles)}
                    className="inline-flex items-center gap-1 text-[11px] font-mono-sci text-cyan-300 hover:text-cyan-200 cursor-pointer"
                  >
                    {copiedSmiles ? (
                      <>
                        <Check className="w-3 h-3" /> Copied
                      </>
                    ) : (
                      <>
                        <Copy className="w-3 h-3" /> Copy
                      </>
                    )}
                  </button>
                </div>
                <code className="block font-mono-sci text-xs text-slate-100 break-all">
                  {selectedMolecule.smiles}
                </code>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs">
                {selectedMolecule.structure_file ? (
                  <span className="inline-flex items-center gap-1.5 font-mono-sci text-teal-300">
                    <FileCode2 className="w-3.5 h-3.5" />
                    {selectedMolecule.structure_file}
                  </span>
                ) : (
                  <span className="text-slate-500">
                    No local SDF file generated yet
                  </span>
                )}

                {selectedMolecule.pubchem_cid && (
                  <a
                    href={`https://pubchem.ncbi.nlm.nih.gov/compound/${selectedMolecule.pubchem_cid}`}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 text-cyan-300 hover:text-cyan-200 font-mono-sci"
                  >
                    <span>PubChem CID {selectedMolecule.pubchem_cid}</span>
                    <ExternalLink className="w-3 h-3" />
                  </a>
                )}
              </div>
            </GlassCard>
          </section>
        )}
      </div>
    </div>
  )
}
