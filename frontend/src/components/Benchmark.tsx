import { useState } from 'react'
import {
  LineChart,
  Line,
  CartesianGrid,
  ResponsiveContainer,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
} from 'recharts'
import {
  curveFor,
  labels,
  sites,
  type Results,
  type Run,
} from '../api/publication'
import { useLabData } from '../context/LabDataContext'
import { EvaluationPanel } from './EvaluationPanel'
import { ResultsPanel } from './ResultsPanel'

const colors = ['#22d3ee', '#c4b5fd']
const fmt = (n: number) => n.toFixed(4)
type Props = {
  mode?: 'analysis' | 'dashboard' | 'runs' | 'ml' | 'results'
  ids?: string[]
}

export function Benchmark({ mode = 'analysis', ids }: Props) {
  const {
    benchmark: data,
    benchmarkError,
    refresh,
    backendStatus,
  } = useLabData()
  if (backendStatus === 'offline') return null
  if (benchmarkError || data?.runs.length === 0)
    return (
      <section className="lab-card" role={benchmarkError ? 'alert' : 'status'}>
        <h2>
          {benchmarkError
            ? 'Benchmark unavailable'
            : 'No validated production results available.'}
        </h2>
        <p>
          {benchmarkError ??
            'Publish a verified CSV and its matching benchmark report to view results.'}
        </p>
        <button className="lab-action" onClick={refresh}>
          Retry benchmark
        </button>
      </section>
    )
  if (!data)
    return (
      <p className="lab-card animate-pulse" role="status">
        Loading production results…
      </p>
    )
  if (mode === 'ml') return <EvaluationPanel data={data} />
  if (mode === 'results') return <ResultsPanel data={data} />
  if (mode === 'runs') return <RunList runs={data.runs} />
  return <Hydration data={data} ids={ids} mode={mode} />
}

function Hydration({ data, ids, mode }: Props & { data: Results }) {
  const { molecules } = useLabData()
  const [id, setId] = useState('all')
  const [seed, setSeed] = useState('all')
  const [site, setSite] = useState('g_polar_oxygen')
  const { runs, stats } = data
  const seeds = [...new Set(runs.map((r) => r.seed))].sort((a, b) => a - b)
  const names =
    ids ?? Object.keys(stats).filter((m) => id === 'all' || id === m)
  const selected = runs.filter(
    (r) =>
      names.includes(r.molecule) && (seed === 'all' || r.seed === Number(seed)),
  )
  const complete =
    names.length > 0 &&
    names.every((m) => selected.some((r) => r.molecule === m))
  const curve = complete ? curveFor(selected, site) : []
  const color = (m: string) => colors[Object.keys(stats).indexOf(m)]
  return (
    <div className="space-y-5">
      <section className="lab-card">
        <div className="flex flex-wrap justify-between items-center gap-3">
          <h2>Radial distribution · g(r)</h2>
          <span className="text-xs text-teal-300 font-mono-sci">
            {complete
              ? selected.length === 1
                ? '1 trajectory in view'
                : selected.length + ' trajectories in view'
              : 'No matching runs'}
          </span>
        </div>
        <div className="flex gap-3 flex-wrap">
          {!ids && (
            <label>
              Molecule
              <select
                aria-label="Molecule"
                value={id}
                onChange={(e) => setId(e.target.value)}
              >
                <option value="all">All measured molecules</option>
                {molecules.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name}
                    {stats[m.id] ? '' : ' · unavailable'}
                  </option>
                ))}
              </select>
            </label>
          )}
          <label>
            Solute site
            <select
              aria-label="RDF site"
              value={site}
              onChange={(e) => setSite(e.target.value)}
            >
              {Object.entries(sites).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </label>
          <label>
            Replica
            <select
              aria-label="Seed"
              value={seed}
              onChange={(e) => setSeed(e.target.value)}
            >
              <option value="all">Mean over {seeds.length} seeds</option>
              {seeds.map((s) => (
                <option key={s} value={s}>
                  Seed {s}
                </option>
              ))}
            </select>
          </label>
        </div>
        {curve.length > 1 ? (
          <div>
            <p className="text-xs mb-4">
              {sites[site]} to water oxygen · g(r) is dimensionless. Hover or
              tap to inspect a distance.
            </p>
            <ResponsiveContainer width="100%" height={310}>
              <LineChart
                data={curve}
                margin={{ top: 8, right: 14, left: 0, bottom: 6 }}
              >
                <CartesianGrid stroke="#25344c" vertical={false} />
                <XAxis
                  dataKey="r"
                  type="number"
                  domain={[0, 10]}
                  height={52}
                  label={{
                    value: 'Separation (Å)',
                    position: 'insideBottom',
                    fill: '#94a3b8',
                  }}
                />
                <YAxis
                  width={46}
                  label={{
                    value: 'g(r)',
                    angle: -90,
                    position: 'insideLeft',
                    fill: '#94a3b8',
                  }}
                />
                <Tooltip
                  contentStyle={{
                    background: '#091326',
                    borderColor: '#334155',
                    borderRadius: 10,
                  }}
                  labelFormatter={(v) => v + ' Å'}
                  formatter={(v: number) => fmt(v)}
                />
                <Legend />
                {names.map((m) => (
                  <Line
                    key={m}
                    name={m}
                    dataKey={m}
                    stroke={color(m)}
                    strokeWidth={2.5}
                    dot={false}
                    isAnimationActive={false}
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <p role="status">
            No production trajectory for this selection. Choose a measured
            molecule to see its fingerprint.
          </p>
        )}
      </section>
      {complete && mode !== 'dashboard' && (
        <>
          <section className="lab-card">
            <h2>Hydration fingerprint</h2>
            <p>
              {seed === 'all'
                ? 'Mean ± sample SD across ' +
                  seeds.length +
                  ' trajectories per molecule.'
                : 'One trajectory per molecule · seed ' + seed + '.'}{' '}
              Shell counts use the nearest heavy atom. The H-bond integral
              measures intermittent correlation.
            </p>
            <div className="overflow-auto">
              <table className="stacked w-full text-left whitespace-nowrap">
                <thead>
                  <tr>
                    <th>Descriptor</th>
                    {names.map((m) => (
                      <th key={m}>{m}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(labels).map(([k, label]) => (
                    <tr key={k} className="border-t border-slate-800">
                      <td className="py-2 pr-5">{label}</td>
                      {names.map((m) => {
                        const row = selected.find((r) => r.molecule === m)
                        const v = stats[m][k]
                        return (
                          <td
                            key={m}
                            data-label={m}
                            className="pr-4 font-mono-sci"
                            style={{ color: color(m) }}
                          >
                            {seed === 'all'
                              ? fmt(v.mean) + ' ± ' + fmt(v.sd)
                              : row
                                ? fmt(row.features[k])
                                : 'Unavailable'}
                          </td>
                        )
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          <RunList runs={selected} />
        </>
      )}
    </div>
  )
}

function RunList({ runs }: { runs: Run[] }) {
  const { scientific_parameters: s, preset_parameters: t } = runs[0].provenance
  return (
    <section className="lab-card">
      <h2>Verified trajectories</h2>
      <p>
        {s.force_field_name} · {s.partial_charge_method.toUpperCase()} ·{' '}
        {s.water_model.toUpperCase()} · {s.temperature_k} K · {s.pressure_bar}{' '}
        bar · {s.timestep_fs} fs · {(s.timestep_fs * t.production_steps) / 1e6}{' '}
        ns per run
      </p>
      {runs.map((r) => (
        <details key={r.sha256}>
          <summary className="cursor-pointer text-teal-300">
            {r.molecule} · seed {r.seed} ·{' '}
            {(t.production_steps / t.dcd_report_interval).toLocaleString(
              'en-US',
            )}{' '}
            expected frames · {r.provenance.status}
          </summary>
          <pre className="text-xs whitespace-pre-wrap break-all mt-3">
            {JSON.stringify({ sha256: r.sha256, ...r.provenance }, null, 2)}
          </pre>
        </details>
      ))}
    </section>
  )
}
