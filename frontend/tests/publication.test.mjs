import assert from 'node:assert/strict'
import test from 'node:test'
import { readFileSync } from 'node:fs'
import {
  curveFor,
  labels,
  parseBenchmark,
  sites,
} from '../src/api/publication.ts'

const publication = () => ({
  ...JSON.parse(
    readFileSync(new URL('../../data/benchmark.json', import.meta.url), 'utf8'),
  ),
  ml_status: 'verified',
})
test('publication exposes all measured descriptors and ML predictions', () => {
  const data = parseBenchmark(publication())
  assert.equal(data.ml?.scores.length, 3)
  assert.deepEqual(Object.keys(data.runs[0].features), Object.keys(labels))
  assert.equal(Object.keys(data.stats).length, 2)
})
for (const site of Object.keys(sites)) {
  test('mean and individual RDF bins for ' + site, () => {
    const { runs } = parseBenchmark(publication())
    const rows = curveFor(runs, site)
    assert.equal(rows.length, 200)
    for (const run of runs) {
      const one = curveFor([run], site)
      const same = runs.filter((r) => r.molecule === run.molecule)
      rows.forEach((row, i) => {
        assert.equal(one[i][run.molecule], run.rdf[i][site])
        assert.equal(
          row[run.molecule],
          same.reduce((n, r) => n + r.rdf[i][site], 0) / same.length,
        )
        assert.equal(one[i].r, Number(run.rdf[i].r_angstrom.toFixed(3)))
      })
    }
  })
}
test('no results and no selected seeds', () => {
  assert.deepEqual(curveFor([], Object.keys(sites)[0]), [])
  assert.equal(parseBenchmark({ runs: [] }).ml, null)
})
for (const [description, mutate] of Object.entries({
  'truncated curve': (d) => d.runs[0].rdf.pop(),
  'bad bin': (d) => (d.runs[0].rdf[0].g_polar_oxygen = null),
  'smoke flag': (d) =>
    (d.runs[0].provenance.is_production_scientific_data = false),
  'missing seed': (d) => d.runs.pop(),
  'duplicate run': (d) => (d.runs[1] = d.runs[0]),
  'missing mean': (d) => delete d.stats['1-propanol'].water_count.mean,
  'invalid count': (d) => (d.runs[0].features.water_count = NaN),
})) {
  test('withhold ' + description, () => {
    const data = publication()
    mutate(data)
    assert.throws(() => parseBenchmark(data))
  })
}
for (const [description, mutate] of Object.entries({
  'bad matrix': (m) => m.scores[0].matrix[0][1]++,
  'score mismatch': (m) => (m.scores[0].macroF1 = -1),
  'wrong seed': (m) => (m.points[0].seed = 42),
  'missing importance': (m) => delete m.importance,
  'invalid PCA': (m) => (m.variance[0] = Infinity),
})) {
  test('keep hydration but reject ' + description, () => {
    const data = publication()
    mutate(data.ml)
    const parsed = parseBenchmark(data)
    assert.equal(parsed.runs.length, 6)
    assert.equal(parsed.ml, null)
    assert.equal(parsed.ml_status, 'invalid')
  })
}
