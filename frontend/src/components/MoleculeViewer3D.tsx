import { useEffect, useRef, useState } from 'react'
import type { MoleculeRecord } from '../types/chemistry'
import { requestJson } from '../api/client'
import { GlassCard } from './ui'

export function MoleculeViewer3D({
  molecule,
}: {
  molecule: MoleculeRecord | null
}) {
  const el = useRef<HTMLDivElement>(null)
  const restyle = useRef<((space: boolean) => void) | null>(null)
  const [status, setStatus] = useState('')
  const [space, setSpace] = useState(false)
  const id = molecule?.id
  const currentStyle = useRef(space)
  useEffect(() => {
    currentStyle.current = space
    restyle.current?.(space)
  }, [space])
  useEffect(() => {
    const element = el.current
    if (!id || !element) return
    const c = new AbortController()
    let dispose = () => {}
    setStatus('Loading coordinates…')
    Promise.all([
      import('3dmol'),
      requestJson<{ sdf: string; source: string }>(
        '/molecules/' + encodeURIComponent(id) + '/structure',
        c.signal,
      ),
    ])
      .then(([mol, r]) => {
        if (c.signal.aborted) return
        if (
          typeof r?.sdf !== 'string' ||
          !r.sdf.includes('M  END') ||
          typeof r.source !== 'string'
        )
          throw Error('Invalid structure')
        const viewer = mol.createViewer(element, { backgroundColor: '#081226' })
        const model = viewer.addModel(r.sdf, 'sdf')
        if (!model.selectedAtoms({}).length) throw Error('No atoms')
        restyle.current = (space: boolean) => {
          viewer.setStyle(
            {},
            space
              ? { sphere: {} }
              : { stick: { radius: 0.14 }, sphere: { scale: 0.24 } },
          )
          viewer.render()
        }
        restyle.current(currentStyle.current)
        viewer.zoomTo()
        viewer.render()
        const observer = new ResizeObserver(() => viewer.resize())
        observer.observe(element)
        dispose = () => {
          observer.disconnect()
          viewer.clear()
        }
        setStatus(r.source)
      })
      .catch(() => {
        if (!c.signal.aborted)
          setStatus(
            '3D view unavailable. Check WebGL and the structure service.',
          )
      })
    return () => {
      c.abort()
      restyle.current = null
      dispose()
      element.replaceChildren()
    }
  }, [id])
  return (
    <GlassCard className="overflow-hidden p-4 space-y-3">
      <div className="flex justify-between gap-3 text-sm">
        <span>{molecule?.name} · 3D</span>
        <button className="text-cyan-300" onClick={() => setSpace(!space)}>
          {space ? 'Ball and stick' : 'Space filling'}
        </button>
      </div>
      <div className="relative h-72 rounded-lg overflow-hidden" ref={el} />
      <p className="text-xs text-slate-300" role="status">
        {status}
      </p>
      <p className="text-xs text-slate-400">Drag to rotate · Scroll to zoom</p>
    </GlassCard>
  )
}
