import type { ReactNode } from 'react'
import { AlertTriangle } from 'lucide-react'

type StatusTone = 'online' | 'offline' | 'warning' | 'info' | 'violet'

interface StatusBadgeProps {
  tone?: StatusTone
  pulse?: boolean
  children: ReactNode
  className?: string
}

const TONE_STYLES: Record<StatusTone, { wrap: string; dot: string }> = {
  online: {
    wrap: 'bg-emerald-500/10 text-emerald-300 border-emerald-400/25',
    dot: 'bg-emerald-400',
  },
  offline: {
    wrap: 'bg-rose-500/10 text-rose-300 border-rose-400/25',
    dot: 'bg-rose-400',
  },
  warning: {
    wrap: 'bg-amber-500/10 text-amber-300 border-amber-400/25',
    dot: 'bg-amber-400',
  },
  info: {
    wrap: 'bg-cyan-500/10 text-cyan-300 border-cyan-400/25',
    dot: 'bg-cyan-400',
  },
  violet: {
    wrap: 'bg-violet-500/10 text-violet-300 border-violet-400/25',
    dot: 'bg-violet-400',
  },
}

export function StatusBadge({
  tone = 'info',
  pulse = false,
  children,
  className = '',
}: StatusBadgeProps) {
  const style = TONE_STYLES[tone]
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border text-[11px] font-medium tracking-wide ${style.wrap} ${className}`}
    >
      <span className="relative flex h-1.5 w-1.5">
        {pulse && (
          <span
            className={`animate-ping absolute inline-flex h-full w-full rounded-full opacity-75 ${style.dot}`}
          />
        )}
        <span className={`relative inline-flex rounded-full h-1.5 w-1.5 ${style.dot}`} />
      </span>
      {children}
    </span>
  )
}

const CATEGORY_STYLES: Record<string, string> = {
  alcohol: 'bg-cyan-500/12 text-cyan-300 border-cyan-400/25',
  organic_acid: 'bg-teal-500/12 text-teal-300 border-teal-400/25',
  pharmaceutical: 'bg-violet-500/12 text-violet-300 border-violet-400/25',
  sugar: 'bg-sky-500/12 text-sky-300 border-sky-400/25',
  amino_acid: 'bg-amber-500/12 text-amber-300 border-amber-400/25',
}

export function CategoryBadge({
  categoryId,
  label,
}: {
  categoryId: string
  label?: string
}) {
  const style =
    CATEGORY_STYLES[categoryId] ??
    'bg-slate-700/40 text-slate-200 border-slate-500/30'
  const text = label ?? categoryId.replace(/_/g, ' ')
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-md border text-[11px] font-medium capitalize ${style}`}
    >
      {text}
    </span>
  )
}

export function SampleBadge({
  label = 'SAMPLE DATA — NOT REAL SIMULATION RESULTS',
}: {
  label?: string
}) {
  return (
    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border border-amber-400/30 bg-amber-500/10 text-amber-200 text-[11px] font-medium">
      <AlertTriangle className="w-3.5 h-3.5 text-amber-300 shrink-0" />
      <span>{label}</span>
    </span>
  )
}
