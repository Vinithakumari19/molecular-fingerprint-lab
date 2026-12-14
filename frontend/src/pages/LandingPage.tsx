import { motion } from 'framer-motion'
import {
  Activity,
  ArrowRight,
  Atom,
  BrainCircuit,
  Database,
  Droplets,
  GitCompare,
  Sparkles,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { BrandLogo } from '../components/BrandLogo'
import { Button, GlassCard, StatusBadge } from '../components/ui'
import { useLabData } from '../context/LabDataContext'

const RESEARCH_STAGES = [
  {
    step: '01',
    title: 'Multi-Molecule Registry',
    status: 'Active',
    description:
      'Structured PubChem-verified catalogue spanning alcohols, organic acids, pharmaceuticals, sugars, and amino acids.',
    icon: Database,
    to: '/molecules',
    accent: 'text-cyan-300 border-cyan-400/25 bg-cyan-500/10',
  },
  {
    step: '02',
    title: 'Aqueous MD Simulation',
    status: 'Workspace Ready',
    description:
      'Explicit-solvent OpenMM molecular dynamics setup to capture surrounding water behaviour around each solute.',
    icon: Activity,
    to: '/simulations',
    accent: 'text-teal-300 border-teal-400/25 bg-teal-500/10',
  },
  {
    step: '03',
    title: 'Hydration Fingerprints',
    status: 'Analysis UI Ready',
    description:
      'Extract radial distribution functions g(r), hydration-shell occupancy, intermittent H-bond correlations, and dipole orientation.',
    icon: Droplets,
    to: '/hydration',
    accent: 'text-sky-300 border-sky-400/25 bg-sky-500/10',
  },
  {
    step: '04',
    title: 'ML Classification & Discovery',
    status: 'Lab UI Ready',
    description:
      'Review grouped predictions to test whether water-shell signatures distinguish molecules and structural isomers.',
    icon: BrainCircuit,
    to: '/ml-lab',
    accent: 'text-violet-300 border-violet-400/25 bg-violet-500/10',
  },
]

export function LandingPage() {
  const { backendStatus, health } = useLabData()

  return (
    <div className="space-y-10 pb-8">
      {/* Atmospheric Hero */}
      <section className="relative overflow-hidden rounded-3xl glass-panel-elevated p-6 sm:p-10 lg:p-12">
        <div className="pointer-events-none absolute -top-24 -right-24 w-80 h-80 rounded-full bg-cyan-500/15 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-24 -left-24 w-80 h-80 rounded-full bg-violet-500/15 blur-3xl" />

        <div className="relative grid grid-cols-1 lg:grid-cols-[1.25fr_0.75fr] gap-8 items-center">
          <div className="space-y-6">
            <div className="flex flex-wrap items-center gap-2.5">
              <StatusBadge tone="info" pulse>
                Computational Chemistry Platform
              </StatusBadge>
              {backendStatus === 'online' && health ? (
                <StatusBadge tone="online" pulse>
                  {health.molecules_loaded} Registry Molecules Live
                </StatusBadge>
              ) : (
                <StatusBadge tone="violet">Hydration benchmark</StatusBadge>
              )}
            </div>

            <div className="space-y-3">
              <h1 className="font-display text-3xl sm:text-4xl lg:text-5xl font-bold leading-[1.1] text-slate-50">
                Discover the{' '}
                <span className="text-gradient-sci">Molecular Signatures</span>{' '}
                Hidden in Water
              </h1>
              <p className="text-sm sm:text-base text-slate-300 leading-relaxed max-w-2xl">
                Molecular Fingerprint Lab investigates a foundational question
                in solvation science:{' '}
                <span className="text-cyan-200 font-medium">
                  “Can the behaviour of surrounding water molecules create
                  unique hydration fingerprints that help distinguish different
                  molecules?”
                </span>
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Link to="/dashboard">
                <Button
                  size="lg"
                  rightIcon={<ArrowRight className="w-4 h-4" />}
                >
                  Open Research Dashboard
                </Button>
              </Link>
              <Link to="/molecules">
                <Button
                  size="lg"
                  variant="secondary"
                  leftIcon={<Atom className="w-4 h-4 text-cyan-300" />}
                >
                  Explore Molecule Registry
                </Button>
              </Link>
              <Link to="/compare">
                <Button
                  size="lg"
                  variant="ghost"
                  leftIcon={<GitCompare className="w-4 h-4" />}
                >
                  Compare Isomers
                </Button>
              </Link>
            </div>
          </div>

          {/* Animated Molecular Hydration Emblem Showcase */}
          <motion.div
            initial={{ opacity: 0, scale: 0.94 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.45 }}
            className="flex flex-col items-center justify-center"
          >
            <div className="relative p-6 rounded-3xl glass-panel border border-cyan-400/25 flex flex-col items-center gap-4 w-full max-w-xs">
              <BrandLogo size="xl" animated />
              <div className="text-center space-y-1">
                <div className="text-xs font-mono-sci uppercase tracking-[0.2em] text-cyan-300">
                  Solvation Shell Concept
                </div>
                <p className="text-xs text-slate-400 leading-relaxed">
                  Central solute cluster surrounded by oriented H₂O molecules
                  and concentric hydration-shell ridges.
                </p>
              </div>
              <div className="w-full grid grid-cols-2 gap-2 pt-1 text-center font-mono-sci text-[11px]">
                <div className="rounded-xl bg-slate-900/75 border border-slate-800 p-2">
                  <div className="text-slate-400">Benchmark Pair</div>
                  <div className="text-cyan-300 font-semibold mt-0.5">
                    1- vs 2-Propanol
                  </div>
                </div>
                <div className="rounded-xl bg-slate-900/75 border border-slate-800 p-2">
                  <div className="text-slate-400">Categories</div>
                  <div className="text-violet-300 font-semibold mt-0.5">
                    {health
                      ? `${health.categories_count} Active`
                      : 'Unavailable'}
                  </div>
                </div>
              </div>
            </div>
          </motion.div>
        </div>
      </section>

      {/* Scientific Motivation */}
      <section className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <GlassCard className="p-6 space-y-2.5 lg:col-span-2">
          <div className="inline-flex items-center gap-2 text-xs font-mono-sci uppercase tracking-wider text-teal-300">
            <Sparkles className="w-3.5 h-3.5" />
            <span>Scientific Motivation</span>
          </div>
          <h2 className="font-display text-xl font-semibold text-slate-100">
            Why Water Behaviour Encodes Molecular Identity
          </h2>
          <p className="text-sm text-slate-300 leading-relaxed">
            Even subtle structural differences—such as moving a hydroxyl group
            from the end carbon in{' '}
            <span className="font-mono-sci text-cyan-300">1-propanol</span> to
            the middle carbon in{' '}
            <span className="font-mono-sci text-cyan-300">2-propanol</span>
            —reshape local hydrophobic exposure, hydrogen-bond geometry, and
            first-shell water ordering. By quantifying those solvent patterns
            across alcohols, acids, drugs, sugars, and amino acids, we aim to
            build interpretable hydration fingerprints for machine learning.
          </p>
        </GlassCard>

        <GlassCard className="p-6 flex flex-col justify-between gap-4">
          <div className="space-y-2">
            <div className="text-xs font-mono-sci uppercase tracking-wider text-violet-300">
              Platform Honesty
            </div>
            <h3 className="font-display text-lg font-semibold text-slate-100">
              Data provenance
            </h3>
            <p className="text-xs text-slate-400 leading-relaxed">
              FastAPI serves the molecule registry and verified trajectory
              summaries. The benchmark covers only the two propanol isomers.
            </p>
          </div>
          <Link
            to="/simulations"
            className="text-xs font-medium text-cyan-300 hover:text-cyan-200 inline-flex items-center gap-1.5"
          >
            <span>Inspect Simulation Preparation</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </GlassCard>
      </section>

      {/* 4-Stage Research Architecture */}
      <section className="space-y-4">
        <div className="flex items-end justify-between">
          <div>
            <div className="text-[11px] font-mono-sci uppercase tracking-[0.2em] text-cyan-400">
              Research Pipeline
            </div>
            <h2 className="font-display text-xl sm:text-2xl font-bold text-slate-50">
              Platform Modules
            </h2>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
          {RESEARCH_STAGES.map((stage) => {
            const Icon = stage.icon
            return (
              <Link key={stage.step} to={stage.to} className="block group">
                <GlassCard
                  variant="interactive"
                  className="p-5 h-full flex flex-col justify-between gap-4"
                >
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <div
                        className={`p-2.5 rounded-xl border ${stage.accent}`}
                      >
                        <Icon className="w-4 h-4" />
                      </div>
                      <span className="font-mono-sci text-xs text-slate-500">
                        STAGE {stage.step}
                      </span>
                    </div>
                    <div className="space-y-1.5">
                      <h3 className="font-display text-base font-semibold text-slate-100 group-hover:text-cyan-200 transition-colors">
                        {stage.title}
                      </h3>
                      <p className="text-xs text-slate-400 leading-relaxed">
                        {stage.description}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center justify-between pt-2 border-t border-slate-800/80 text-[11px] font-mono-sci text-slate-400">
                    <span>{stage.status}</span>
                    <ArrowRight className="w-3.5 h-3.5 text-cyan-400 group-hover:translate-x-0.5 transition-transform" />
                  </div>
                </GlassCard>
              </Link>
            )
          })}
        </div>
      </section>
    </div>
  )
}
