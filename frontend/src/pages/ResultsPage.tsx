import { Benchmark } from '../components/Benchmark'
import { SectionHeader } from '../components/ui'

export function ResultsPage() {
  return (
    <div className="space-y-6 pb-8">
      <SectionHeader
        eyebrow="Production benchmark"
        title="Results & provenance"
        description="Follow a measurement from the two isomer means to the individual trajectories behind them."
      />
      <Benchmark mode="results" />
    </div>
  )
}
