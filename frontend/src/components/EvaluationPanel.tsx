import {
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  ScatterChart,
  Scatter,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { labels, type Results } from '../api/publication'
import { useLabData } from '../context/LabDataContext'

const percent = (n: number) => (100 * n).toFixed(1) + '%'
export function EvaluationPanel({ data }: { data: Results }) {
  const { refresh } = useLabData()
  const { ml, runs, ml_status } = data
  if (!ml)
    return (
      <section
        className="lab-card"
        role={ml_status === 'invalid' ? 'alert' : 'status'}
      >
        <h2>
          {ml_status === 'invalid'
            ? 'Evaluation failed validation'
            : 'No evaluation available'}
        </h2>
        <p>
          Publish the matching grouped evaluation with the production runs.
          Hydration results are still available.
        </p>
        <button onClick={refresh} className="lab-action">
          Retry evaluation
        </button>
      </section>
    )
  const folds = new Set(runs.map((r) => r.seed)).size
  return (
    <div className="space-y-5">
      <section className="lab-card">
        <h2>Leave one seed pair out</h2>
        <p>
          {runs.length} trajectories · {folds} folds ·{' '}
          {runs.length - ml.classes.length} training runs and{' '}
          {ml.classes.length} held out per fold. Each model sees seven
          trajectory averages. Scaling is fit within each training fold.
        </p>
        <p className="text-amber-200">
          Exploratory results for these two isomers only. With so few runs, even
          perfect scores cannot establish performance on new molecules.
        </p>
        <div className="grid md:grid-cols-3 gap-4">
          {ml.scores.map((s) => (
            <div
              className="bg-slate-950/60 rounded-xl p-4 space-y-4"
              key={s.name}
            >
              <h3 className="font-semibold text-base text-white">{s.name}</h3>
              {(
                [
                  ['Accuracy', s.accuracy],
                  ['Macro F1', s.macroF1],
                ] as const
              ).map(([title, v]) => (
                <div key={title}>
                  <div className="flex justify-between mb-1.5">
                    <span>{title}</span>
                    <strong>
                      {title === 'Accuracy' ? percent(v) : v.toFixed(3)}
                    </strong>
                  </div>
                  <div className="h-1.5 rounded bg-slate-800">
                    <div
                      className={
                        title === 'Accuracy'
                          ? 'h-full rounded bg-cyan-400'
                          : 'h-full rounded bg-violet-400'
                      }
                      style={{ width: percent(v) }}
                    />
                  </div>
                </div>
              ))}
              <table className="w-full text-center text-xs">
                <caption className="mb-2 text-slate-400">
                  Actual ↓ · Predicted →
                </caption>
                <thead>
                  <tr>
                    <th />
                    {ml.classes.map((m) => (
                      <th className="font-normal py-1" key={m}>
                        {m}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {s.matrix.map((row, i) => (
                    <tr key={i}>
                      <th className="font-normal">{ml.classes[i]}</th>
                      {row.map((n, j) => (
                        <td
                          key={j}
                          className="p-2 border border-slate-950"
                          style={{
                            background:
                              'rgba(20,184,166,' +
                              (0.06 + (0.55 * n) / folds) +
                              ')',
                          }}
                        >
                          {n}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
              <details>
                <summary className="text-cyan-300 cursor-pointer">
                  Held-out predictions
                </summary>
                {runs.map((r, i) => (
                  <p className="mt-2 text-xs" key={r.sha256}>
                    {r.molecule} · {r.seed} → {ml.classes[s.predictions[i]]}
                  </p>
                ))}
              </details>
            </div>
          ))}
        </div>
      </section>
      <div className="grid xl:grid-cols-2 gap-5">
        <section className="lab-card">
          <h2>Principal components</h2>
          <p>
            PC1 and PC2 explain {ml.variance.map(percent).join(' and ')} of
            standardized variance. This projection uses all {runs.length} runs
            for display only.
          </p>
          <ResponsiveContainer width="100%" height={285}>
            <ScatterChart margin={{ top: 16, right: 14, bottom: 6, left: 0 }}>
              <CartesianGrid stroke="#25344c" />
              <XAxis
                type="number"
                dataKey="x"
                name="PC1"
                height={50}
                label={{
                  value: 'PC1',
                  position: 'insideBottom',
                  fill: '#94a3b8',
                }}
              />
              <YAxis
                type="number"
                dataKey="y"
                name="PC2"
                width={45}
                label={{
                  value: 'PC2',
                  position: 'insideLeft',
                  angle: -90,
                  fill: '#94a3b8',
                }}
              />
              <Tooltip
                content={({ payload }) => {
                  const pt = payload?.[0]?.payload
                  return pt ? (
                    <div className="p-3 bg-slate-950 rounded-xl">
                      {pt.molecule} · seed {pt.seed}
                      <br />
                      PC1 {pt.x.toFixed(3)} · PC2 {pt.y.toFixed(3)}
                    </div>
                  ) : null
                }}
              />
              <Legend />
              {ml.classes.map((m, i) => (
                <Scatter
                  key={m}
                  name={m}
                  isAnimationActive={false}
                  fill={i ? '#c4b5fd' : '#22d3ee'}
                  data={ml.points.filter((p) => p.molecule === m)}
                />
              ))}
            </ScatterChart>
          </ResponsiveContainer>
        </section>
        <section className="lab-card">
          <h2>Random forest importance</h2>
          <p>
            Mean training-fold impurity reduction. Small samples make rankings
            unstable.
          </p>
          {Object.entries(ml.importance)
            .sort((a, b) => b[1] - a[1])
            .map(([k, v]) => (
              <div key={k}>
                <div className="flex justify-between gap-2 text-xs mb-1">
                  <span>{labels[k]}</span>
                  <span>{percent(v)}</span>
                </div>
                <div className="h-1.5 rounded bg-slate-800">
                  <div
                    className="h-full bg-cyan-400 rounded"
                    style={{ width: percent(v) }}
                  />
                </div>
              </div>
            ))}
        </section>
      </div>
    </div>
  )
}
