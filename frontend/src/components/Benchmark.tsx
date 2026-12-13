import { useState, useEffect } from 'react'
import {
  LineChart,
  Line,
  CartesianGrid,
  ResponsiveContainer,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  ScatterChart,
  Scatter,
} from 'recharts'
import { requestJson } from '../api/client'
import { useLabData } from '../context/LabDataContext'

type Run = {
  molecule: string
  seed: number
  features: Record<string, number>
  sha256: string
  provenance: Record<string, unknown>
  rdf: Record<string, number>[]
}
type Results = {
  runs: Run[]
  stats: Record<
    string,
    Record<string, { mean: number; sd: number; se: number }>
  >
  ml: null | {
    scores: {
      name: string
      accuracy: number
      macroF1: number
      matrix: number[][]
    }[]
    importance: Record<string, number>
    variance: number[]
    points: { molecule: string; seed: number; x: number; y: number }[]
  }
}
const colors = ['#22d3ee', '#c4b5fd']
const style = {
  background: '#091326',
  border: '1px solid #334155',
  borderRadius: 10,
}
const select =
  'bg-slate-900 border border-slate-700 rounded-lg py-2 px-3 text-sm'
const card =
  'glass-panel rounded-2xl p-5 space-y-4 text-sm text-slate-300 overflow-auto'
const title = 'text-lg text-white font-semibold'
const fmt = (n: number) => n.toFixed(4)
const label = (s: string) => s.replaceAll('_', ' ')
export function useBenchmark() {
  const { lastSyncedAt, loading } = useLabData()
  const [data, set] = useState<Results | null>(null)
  const [error, fail] = useState(false)
  useEffect(() => {
    if (loading) return
    const c = new AbortController()
    fail(false)
    set(null)
    requestJson<Results>('/benchmark', c.signal)
      .then((v) => {
        if (!c.signal.aborted) set(v)
      })
      .catch(() => {
        if (!c.signal.aborted) fail(true)
      })
    return () => c.abort()
  }, [lastSyncedAt, loading])
  return { data, error }
}
export function Benchmark({
  mode = 'analysis',
  ids,
}: {
  mode?: string
  ids?: string[]
}) {
  const { data, error } = useBenchmark()
  const { molecules, refresh } = useLabData()
  const [id, setId] = useState('all')
  const [seed, setSeed] = useState('all')
  const [site, setSite] = useState('g_polar_oxygen')
  if (error)
    return (
      <div role="alert" className={card}>
        Benchmark unavailable.{' '}
        <button
          className="text-cyan-300"
          onClick={() => {
            refresh()
          }}
        >
          Retry
        </button>
      </div>
    )
  if (!data) return <p role="status">Loading verified results…</p>
  if (!data.runs.length)
    return <p className={card}>No validated production results available.</p>
  const { runs, stats, ml } = data
  const names = Object.keys(stats).filter((m) =>
    ids ? ids.includes(m) : id === 'all' || id === m,
  )
  const selected = runs.filter(
    (r) =>
      names.includes(r.molecule) && (seed === 'all' || r.seed === Number(seed)),
  )
  if (mode === 'ml')
    return !ml ? (
      <p>No evaluation available.</p>
    ) : (
      <div className="space-y-5">
        <section className={card}>
          <h2 className={title}>Leave one seed pair out</h2>
          <p>
            Six runs · three folds · four training runs and two held out per
            fold. Scores describe these isomers only. Each prediction uses one
            trajectory average. Chance accuracy for balanced random guesses is
            50%.
          </p>
          <div className="grid md:grid-cols-3 gap-4">
            {ml.scores.map((s) => (
              <div
                key={s.name}
                className="bg-slate-950/60 rounded-xl p-4 space-y-3"
              >
                <h3 className="font-semibold text-cyan-200">{s.name}</h3>
                <p>
                  Accuracy {(100 * s.accuracy).toFixed(1)}% · Macro F1{' '}
                  {s.macroF1.toFixed(3)}
                </p>
                <table className="w-full text-center">
                  <thead>
                    <tr>
                      <th>Actual ↓</th>
                      <th>Pred. 1</th>
                      <th>Pred. 2</th>
                    </tr>
                  </thead>
                  <tbody>
                    {s.matrix.map((row, i) => (
                      <tr key={i}>
                        <th>{i + 1}-propanol</th>
                        {row.map((n, j) => (
                          <td
                            key={j}
                            className={i === j ? 'bg-teal-900' : 'bg-slate-800'}
                          >
                            {n}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ))}
          </div>
        </section>
        <div className="grid lg:grid-cols-2 gap-5">
          <section className={card}>
            <h2 className={title}>PCA of all six runs</h2>
            <p>
              Descriptive only. PC1 and PC2 explain{' '}
              {ml.variance.map((x) => (100 * x).toFixed(1) + '%').join(' and ')}{' '}
              of standardized variance.
            </p>
            <ResponsiveContainer width="100%" height={275}>
              <ScatterChart>
                <CartesianGrid stroke="#25344c" />
                <XAxis
                  type="number"
                  dataKey="x"
                  name="PC1"
                  tickFormatter={fmt}
                />
                <YAxis
                  type="number"
                  dataKey="y"
                  name="PC2"
                  tickFormatter={fmt}
                />
                <Tooltip contentStyle={style} />
                <Legend />
                {names.map((m, i) => (
                  <Scatter
                    key={m}
                    name={m}
                    fill={colors[i]}
                    data={ml.points.filter((p) => p.molecule === m)}
                  />
                ))}
              </ScatterChart>
            </ResponsiveContainer>
          </section>
          <section className={card}>
            <h2 className={title}>Random forest importance</h2>
            <p>
              Mean training-fold impurity reduction. Rankings are unstable with
              four runs per fit.
            </p>
            {Object.entries(ml.importance)
              .sort((a, b) => b[1] - a[1])
              .map(([k, v]) => (
                <div key={k}>
                  {label(k)} · {(100 * v).toFixed(1)}%
                  <div className="h-1.5 rounded bg-slate-800">
                    <div
                      className="h-full bg-cyan-400 rounded"
                      style={{ width: v * 100 + '%' }}
                    />
                  </div>
                </div>
              ))}
          </section>
        </div>
      </div>
    )
  const curve = runs[0].rdf.map((bin, i) =>
    Object.fromEntries([
      ['r', Number(bin.r_angstrom.toFixed(3))],
      ...names.map((m) => {
        const group = selected.filter((r) => r.molecule === m)
        return [
          m,
          group.reduce((sum, r) => sum + r.rdf[i][site], 0) / group.length,
        ]
      }),
    ]),
  )
  return (
    <div className="space-y-5">
      {mode !== 'runs' && (
        <section className={card}>
          <h2 className={title}>Radial distribution · g(r)</h2>
          <div className="flex gap-3 flex-wrap">
            {!ids && (
              <select
                className={select}
                aria-label="Molecule"
                value={id}
                onChange={(e) => setId(e.target.value)}
              >
                <option value="all">Both propanols</option>
                {molecules.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name}
                    {stats[m.id] ? '' : ' · unavailable'}
                  </option>
                ))}
              </select>
            )}
            <select
              className={select}
              aria-label="RDF site"
              value={site}
              onChange={(e) => setSite(e.target.value)}
            >
              <option value="g_polar_oxygen">Alcohol oxygen</option>
              <option value="g_nonpolar_carbon">Carbon</option>
              <option value="g_heavy_total">All heavy atoms</option>
            </select>
            <select
              className={select}
              aria-label="Seed"
              value={seed}
              onChange={(e) => setSeed(e.target.value)}
            >
              <option value="all">Three-run mean</option>
              {[101, 202, 303].map((s) => (
                <option key={s} value={s}>
                  Seed {s}
                </option>
              ))}
            </select>
          </div>
          {names.length ? (
            <>
              <p>
                Distance from the selected site to water oxygen (Å). Drag over
                the curve or hover to inspect values.
              </p>
              <ResponsiveContainer width="100%" height={310}>
                <LineChart data={curve}>
                  <CartesianGrid stroke="#25344c" />
                  <XAxis dataKey="r" type="number" domain={[0, 10]} />
                  <YAxis />
                  <Tooltip
                    contentStyle={style}
                    formatter={(v: number) => fmt(v)}
                  />
                  <Legend />
                  {names.map((m, i) => (
                    <Line
                      key={m}
                      name={m}
                      dataKey={m}
                      stroke={colors[i]}
                      strokeWidth={2}
                      dot={false}
                      isAnimationActive={false}
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </>
          ) : (
            <p>No production trajectory for this selection.</p>
          )}
        </section>
      )}
      {names.length > 0 && mode !== 'runs' && mode !== 'dashboard' && (
        <section className={card}>
          <h2 className={title}>Hydration fingerprint</h2>
          <p>
            {seed === 'all'
              ? 'Mean ± sample SD across three independent trajectories per molecule.'
              : 'One trajectory per molecule.'}{' '}
            Shell counts use the nearest heavy atom. Residence values integrate
            intermittent hydrogen-bond correlation through 50 ps.
          </p>
          <table className="w-full text-left whitespace-nowrap">
            <thead>
              <tr>
                <th>Descriptor</th>
                {names.map((m) => (
                  <th key={m}>{m}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {Object.keys(stats[names[0]]).map((k) => (
                <tr key={k} className="border-t border-slate-800">
                  <td className="py-2 pr-6">{label(k)}</td>
                  {names.map((m, i) => (
                    <td
                      className="pr-5 font-mono"
                      style={{ color: colors[i] }}
                      key={m}
                    >
                      {seed === 'all'
                        ? fmt(stats[m][k].mean) + ' ± ' + fmt(stats[m][k].sd)
                        : fmt(
                            selected.find((r) => r.molecule === m)!.features[k],
                          )}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
      {mode !== 'dashboard' && selected.length > 0 && (
        <section className={card}>
          <h2 className={title}>Verified trajectories</h2>
          <p>
            Sage 2.1.0 · AM1-BCC · TIP3P · 298.15 K · 1 bar · 2 fs · 3 ns per
            run
          </p>
          {selected.map((r) => (
            <details key={r.sha256}>
              <summary className="cursor-pointer text-teal-300">
                {r.molecule} · seed {r.seed} · 3,000 frames · completed
              </summary>
              <pre className="text-xs whitespace-pre-wrap break-all mt-3">
                {JSON.stringify({ sha256: r.sha256, ...r.provenance }, null, 2)}
              </pre>
            </details>
          ))}
        </section>
      )}
    </div>
  )
}
