// Keep in publisher order. The first seven measurements are classifier inputs.
export const labels: Record<string, string> = {
  water_count: 'First-shell waters · count',
  hydrogen_bonds: 'Solute–water H bonds · count',
  rdf_peak: 'Alcohol O–water O peak · g(r)',
  rdf_peak_r_angstrom: 'O–O peak distance · Å',
  hbond_residence_ps: 'Intermittent H-bond integral · ps',
  dipole_cos_theta_shell1: 'Water orientation · ⟨cos θ⟩',
  tetrahedral_order_q_shell1: 'Tetrahedral order · q',
  shell1_polar_waters: 'First shell, polar · waters',
  shell1_nonpolar_waters: 'First shell, nonpolar only · waters',
  shell2_waters: 'Second shell · waters',
  rdf_carbon_peak: 'Carbon–water O peak · g(r)',
  hbonds_donor: 'Solute as donor · bonds',
  hbonds_acceptor: 'Solute as acceptor · bonds',
  water_count_std: 'First-shell SD over frames · waters',
  hbonds_std: 'H-bond SD over frames · bonds',
  rdf_min1_r_angstrom: 'O–O minimum distance · Å',
}
export const sites: Record<string, string> = {
  g_polar_oxygen: 'Alcohol oxygen',
  g_nonpolar_carbon: 'Carbon',
  g_heavy_total: 'All heavy atoms',
}
export type Run = {
  molecule: string
  seed: number
  features: Record<string, number>
  sha256: string
  provenance: {
    molecule_id: string
    seed: number
    preset: string
    status: string
    is_production_scientific_data: boolean
    scientific_parameters: {
      temperature_k: number
      pressure_bar: number
      timestep_fs: number
      force_field_name: string
      water_model: string
      partial_charge_method: string
    }
    preset_parameters: {
      production_steps: number
      dcd_report_interval: number
      replicate_seeds: number[]
      is_production_scientific_data: boolean
    }
  }
  rdf: Record<string, number>[]
}
export type Evaluation = {
  classes: string[]
  scores: {
    name: string
    accuracy: number
    macroF1: number
    matrix: number[][]
    predictions: number[]
  }[]
  variance: number[]
  importance: Record<string, number>
  points: { molecule: string; seed: number; x: number; y: number }[]
}
export type Results = {
  runs: Run[]
  stats: Record<
    string,
    Record<string, { mean: number; sd: number; se: number }>
  >
  ml: Evaluation | null
  ml_status: 'verified' | 'invalid' | 'missing'
}
const finite = Number.isFinite
const fraction = (v: number) => finite(v) && v >= 0 && v <= 1
const keys = Object.keys(labels)

function validReport(report: Evaluation, runs: Run[], names: string[]) {
  const { classes, scores, variance, importance, points } = report
  if (
    !Array.isArray(classes) ||
    classes.length !== names.length ||
    !names.every((m) => classes.includes(m))
  )
    return false
  if (
    !Array.isArray(scores) ||
    scores.length !== 3 ||
    new Set(scores.map((s) => s.name)).size !== scores.length
  )
    return false
  for (const s of scores) {
    if (
      typeof s.name !== 'string' ||
      !s.name.trim() ||
      !fraction(s.accuracy) ||
      !fraction(s.macroF1) ||
      !Array.isArray(s.predictions) ||
      s.predictions.length !== runs.length
    )
      return false
    const matrix = [
      [0, 0],
      [0, 0],
    ]
    for (const [i, p] of s.predictions.entries()) {
      if (p !== 0 && p !== 1) return false
      matrix[classes.indexOf(runs[i].molecule)][p]++
    }
    if (JSON.stringify(matrix) !== JSON.stringify(s.matrix)) return false
    const [[a, b], [c, d]] = matrix
    const macro = a / (2 * a + b + c) + d / (2 * d + b + c)
    if (
      Math.abs(s.accuracy - (a + d) / runs.length) > 1e-9 ||
      Math.abs(s.macroF1 - macro) > 1e-9
    )
      return false
  }
  return (
    Array.isArray(variance) &&
    variance.length === 2 &&
    variance.every(fraction) &&
    variance[0] + variance[1] <= 1.000001 &&
    Object.keys(importance).length === 7 &&
    keys.slice(0, 7).every((k) => fraction(importance[k])) &&
    Array.isArray(points) &&
    points.length === runs.length &&
    points.every(
      (p, i) =>
        p.molecule === runs[i].molecule &&
        p.seed === runs[i].seed &&
        finite(p.x) &&
        finite(p.y),
    )
  )
}

export function parseBenchmark(value: unknown): Results {
  const d = value as Results
  const invalid =
    'Incomplete or invalid production results. Check the run records and RDF bins.'
  if (!d || !Array.isArray(d.runs)) throw Error(invalid)
  if (!d.runs.length)
    return { runs: [], stats: {}, ml: null, ml_status: 'missing' }
  const names = Object.keys(d.stats ?? {})
  const seeds = d.runs[0]?.provenance?.preset_parameters?.replicate_seeds
  if (
    names.length !== 2 ||
    !Array.isArray(seeds) ||
    seeds.length !== 3 ||
    new Set(seeds).size !== seeds.length ||
    !seeds.every((s) => Number.isInteger(s) && s > 0) ||
    d.runs.length !== names.length * seeds.length ||
    new Set(d.runs.map((r) => r?.sha256)).size !== d.runs.length
  )
    throw Error(invalid)
  for (const m of names) {
    if (
      !seeds.every((s) => d.runs.some((r) => r?.seed === s && r.molecule === m))
    )
      throw Error(invalid)
    for (const k of keys) {
      const v = d.stats[m]?.[k]
      if (
        !v ||
        !finite(v.mean) ||
        !finite(v.sd) ||
        !finite(v.se) ||
        v.sd < 0 ||
        v.se < 0
      )
        throw Error(invalid)
    }
  }
  for (const r of d.runs) {
    const p = r.provenance,
      s = p?.scientific_parameters,
      t = p?.preset_parameters
    if (
      !p ||
      p.preset !== 'research_production' ||
      p.status !== 'completed' ||
      p.is_production_scientific_data !== true ||
      t?.is_production_scientific_data !== true ||
      p.seed !== r.seed ||
      p.molecule_id !== r.molecule ||
      JSON.stringify(t.replicate_seeds) !== JSON.stringify(seeds) ||
      !s ||
      ![
        t.production_steps,
        t.dcd_report_interval,
        s.temperature_k,
        s.pressure_bar,
        s.timestep_fs,
      ].every((n) => finite(n) && n > 0) ||
      ![s.force_field_name, s.water_model, s.partial_charge_method].every(
        (v) => typeof v === 'string',
      ) ||
      typeof r.sha256 !== 'string' ||
      !/^[a-f0-9]{64}$/.test(r.sha256) ||
      !keys.every((k) => finite(r.features?.[k])) ||
      !Array.isArray(r.rdf) ||
      r.rdf.length !== 200 ||
      !r.rdf.every(
        (bin, i) =>
          finite(bin?.r_angstrom) &&
          Math.abs(bin.r_angstrom - (i + 0.5) * 0.05) < 0.0001 &&
          Object.keys(sites).every((k) => finite(bin[k]) && bin[k] >= 0),
      )
    )
      throw Error(invalid)
  }
  if (d.ml == null)
    return {
      ...d,
      ml: null,
      ml_status: d.ml_status === 'invalid' ? 'invalid' : 'missing',
    }
  try {
    if (d.ml_status === 'verified' && validReport(d.ml, d.runs, names)) return d
  } catch {
    /* Discard malformed metrics without losing hydration results. */
  }
  return { ...d, ml: null, ml_status: 'invalid' }
}

export function curveFor(group: Run[], site: string) {
  if (!group.length || !Object.hasOwn(sites, site)) return []
  const names = [...new Set(group.map((r) => r.molecule))]
  return group[0].rdf.map((bin, i) =>
    Object.fromEntries([
      ['r', Number(bin.r_angstrom.toFixed(3))],
      ...names.map((m) => {
        const rows = group.filter((r) => r.molecule === m)
        return [
          m,
          rows.reduce((sum, r) => sum + r.rdf[i][site], 0) / rows.length,
        ]
      }),
    ]),
  )
}
