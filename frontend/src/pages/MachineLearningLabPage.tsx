import { BrainCircuit, Database, Lock, Sliders, Sparkles } from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { BackendStatusBanner } from '../components/BackendStatusBanner'
import {
  Button,
  GlassCard,
  MetricCard,
  SampleBadge,
  SectionHeader,
  StatusBadge,
} from '../components/ui'
import { useLabData } from '../context/LabDataContext'

// Illustrative preview geometry only — not trained ML output.
const SAMPLE_EMBEDDING_POINTS = [
  { x: -2.1, y: 1.4, label: 'Sample Alcohol Cluster' },
  { x: -1.7, y: 1.8, label: 'Sample Alcohol Cluster' },
  { x: 1.5, y: 1.9, label: 'Sample Sugar Cluster' },
  { x: 1.9, y: 1.3, label: 'Sample Sugar Cluster' },
  { x: 0.4, y: -1.6, label: 'Sample Acid Cluster' },
  { x: 0.8, y: -1.2, label: 'Sample Acid Cluster' },
]

const SAMPLE_FEATURE_IMPORTANCE = [
  { feature: 'H-Bond Lifetime', weight: 0.34 },
  { feature: '1st Shell Occupancy', weight: 0.28 },
  { feature: 'RDF 1st Peak g(r)', weight: 0.22 },
  { feature: 'Dipole Cos(θ)', weight: 0.16 },
]

export function MachineLearningLabPage() {
  const { backendStatus, health, error, refresh } = useLabData()

  return (
    <div className="space-y-6 pb-8">
      <SectionHeader
        eyebrow="Phase 4 Machine Learning Workspace · Preview Mode"
        title="Machine Learning Lab"
        description="Interface for hydration dataset curation, classifier/embedding training, cross-validation, and feature attribution."
        actions={
          <StatusBadge tone="violet">
            ML Training Unavailable Until Phase 4
          </StatusBadge>
        }
      />

      <BackendStatusBanner
        backendStatus={backendStatus}
        error={error}
        onRetry={refresh}
      />

      {/* Live Dataset Readiness vs Unavailable Training Notice */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <MetricCard
          label="Registered Classes"
          value={health ? health.categories_count : '—'}
          unit="categories"
          hint="Live count from FastAPI registry."
          icon={<Database className="w-4 h-4" />}
          accent="cyan"
        />
        <MetricCard
          label="Simulated Feature Rows"
          value={0}
          unit="vectors"
          hint="Waiting for OpenMM hydration fingerprint extraction."
          icon={<Sliders className="w-4 h-4" />}
          accent="teal"
        />
        <MetricCard
          label="Cross-Val Accuracy"
          value="Not Trained"
          hint="No synthetic accuracy metrics are displayed."
          icon={<BrainCircuit className="w-4 h-4" />}
          accent="violet"
        />
        <MetricCard
          label="Best Model"
          value="Unavailable"
          hint="Random Forest / SVM / XGBoost unlock after feature generation."
          icon={<Sparkles className="w-4 h-4" />}
          accent="amber"
        />
      </div>

      {/* Model Configuration & Disabled Training Controls */}
      <GlassCard className="p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4 border border-violet-400/25">
        <div className="space-y-1.5">
          <div className="flex items-center gap-2">
            <Lock className="w-4 h-4 text-violet-300" />
            <h2 className="font-display text-base font-semibold text-slate-100">
              Training &amp; Evaluation Pipeline (Locked)
            </h2>
          </div>
          <p className="text-xs text-slate-400 leading-relaxed max-w-2xl">
            Once hydration fingerprint vectors are computed from MD trajectories,
            this module will run scaffold/isomer-aware splits, train classifiers,
            and compute SHAP/permutation feature importance.
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5 shrink-0">
          <Button variant="violet" disabled leftIcon={<Lock className="w-3.5 h-3.5" />}>
            Train Models (Requires MD Features)
          </Button>
          <Button variant="secondary" disabled>
            Export Dataset
          </Button>
        </div>
      </GlassCard>

      {/* Illustrative ML Visualizations */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <GlassCard className="p-5 space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 className="font-display text-base font-semibold text-slate-100">
                2D Fingerprint Embedding Space (PCA / UMAP)
              </h2>
              <p className="text-xs text-slate-400">
                Illustrative layout for exploring separation between chemical classes.
              </p>
            </div>
            <SampleBadge />
          </div>

          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ScatterChart>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis type="number" dataKey="x" name="Component 1" stroke="#94a3b8" fontSize={11} />
                <YAxis type="number" dataKey="y" name="Component 2" stroke="#94a3b8" fontSize={11} />
                <Tooltip
                  cursor={{ strokeDasharray: '3 3' }}
                  contentStyle={{
                    backgroundColor: '#091126',
                    borderColor: 'rgba(139,92,246,0.3)',
                    borderRadius: '10px',
                    fontSize: '12px',
                  }}
                />
                <Scatter
                  name="Sample Coordinates"
                  data={SAMPLE_EMBEDDING_POINTS}
                  fill="#a78bfa"
                />
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        <GlassCard className="p-5 space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 className="font-display text-base font-semibold text-slate-100">
                Feature Importance Attribution
              </h2>
              <p className="text-xs text-slate-400">
                Illustrative chart for ranking which water observables distinguish solutes.
              </p>
            </div>
            <SampleBadge />
          </div>

          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={SAMPLE_FEATURE_IMPORTANCE} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis type="number" stroke="#94a3b8" fontSize={11} />
                <YAxis
                  type="category"
                  dataKey="feature"
                  stroke="#94a3b8"
                  fontSize={11}
                  width={125}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#091126',
                    borderColor: 'rgba(34,211,238,0.3)',
                    borderRadius: '10px',
                    fontSize: '12px',
                  }}
                />
                <Bar
                  dataKey="weight"
                  name="Sample Importance"
                  fill="#22d3ee"
                  radius={[0, 6, 6, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>
      </div>
    </div>
  )
}
