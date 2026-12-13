import { Benchmark } from '../components/Benchmark'

export function MachineLearningLabPage() {
  return (
    <div className="space-y-6 pb-8">
      <p className="uppercase tracking-widest text-cyan-300 text-xs">
        Propanol isomers · Production benchmark
      </p>

      <h1 className="text-3xl font-semibold text-white">
        Machine learning lab
      </h1>

      <Benchmark mode="ml" />
    </div>
  )
}
