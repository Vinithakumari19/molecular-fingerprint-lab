import { useState } from 'react'
import { Link } from 'react-router-dom'
import { labels, type Results } from '../api/publication'

export function ResultsPanel({ data }: { data: Results }) {
  const [key, setKey] = useState('water_count')
  const names = Object.keys(data.stats)
  const { runs, stats } = data
  const delta = stats[names[1]][key].mean - stats[names[0]][key].mean
  return (
    <div className="space-y-5">
      <section className="lab-card">
        <div className="flex flex-wrap justify-between items-center gap-3">
          <div>
            <h2>Descriptor summary</h2>
            <p>Mean ± sample SD across seeds</p>
          </div>
          <label>
            Measurement
            <select
              aria-label="Measurement"
              value={key}
              onChange={(e) => setKey(e.target.value)}
            >
              {Object.entries(labels).map(([k, label]) => (
                <option key={k} value={k}>
                  {label}
                </option>
              ))}
            </select>
          </label>
        </div>
        <div className="grid gap-3 md:grid-cols-3">
          {names.map((m, i) => (
            <div key={m} className="rounded-xl bg-slate-950/60 p-4">
              <div className={i ? 'text-violet-300' : 'text-cyan-300'}>{m}</div>
              <p className="text-xl my-2 font-mono-sci text-white">
                {stats[m][key].mean.toFixed(4)} ± {stats[m][key].sd.toFixed(4)}
              </p>
              <p className="text-xs">
                Standard error {stats[m][key].se.toFixed(4)}
              </p>
            </div>
          ))}
          <div className="rounded-xl bg-slate-950/60 p-4">
            <p className="text-teal-300">Difference in means</p>
            <p className="text-xl my-2 font-mono-sci text-white">
              {delta > 0 ? '+' : ''}
              {delta.toFixed(4)}
            </p>
            <p className="text-xs">
              {names[1]} minus {names[0]}
            </p>
          </div>
        </div>
      </section>
      <section className="lab-card">
        <h2>Trajectory provenance</h2>
        <p>
          Six production trajectories cover two propanol isomers, with three
          independent seeds per isomer. Each trajectory spans 3 ns, for 18 ns
          of aggregate production. We extracted 16 hydration descriptors per
          trajectory and used seven for classification.
        </p>
        <p>
          {data.ml_status === 'verified' &&
            data.ml?.scores.every((score) => score.accuracy === 1) &&
            'Each classifier achieved 100% accuracy on six held-out predictions. This result is reproducible but exploratory. '}
          Generalisation to unseen molecules and simulation convergence have
          not been demonstrated. No external experimental validation was performed.
        </p>
        <div className="overflow-auto">
          <table className="stacked w-full text-left min-w-[510px]">
            <thead>
              <tr>
                <th>Molecule</th>
                <th>Seed</th>
                <th>{labels[key]}</th>
                <th>SHA-256</th>
              </tr>
            </thead>
            <tbody>
              {runs.map((r) => (
                <tr key={r.sha256} className="border-t border-slate-800">
                  <td className="py-3 pr-3">{r.molecule}</td>
                  <td data-label="Seed" className="pr-3">
                    {r.seed}
                  </td>
                  <td
                    data-label={labels[key]}
                    className="font-mono-sci text-white"
                  >
                    {r.features[key].toFixed(5)}
                  </td>
                  <td data-label="SHA-256" className="w-1/3">
                    <details className="font-mono-sci text-xs">
                      <summary className="cursor-pointer text-cyan-300">
                        {r.sha256.slice(0, 12)}…
                      </summary>
                      <p className="break-all py-2">{r.sha256}</p>
                    </details>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="text-xs text-slate-400">
          Expand a SHA-256 digest to identify the original production DCD.
          Separate archival copies correct the DCD terminal step and the final
          PDB box dimensions. Coordinates, per-frame cells and published results
          are unchanged.
        </p>
      </section>
      <div className="flex flex-wrap gap-3">
        <Link className="lab-action" to="/hydration">
          View hydration curves →
        </Link>
        <Link className="lab-action" to="/ml-lab">
          Review model evaluation →
        </Link>
      </div>
    </div>
  )
}
