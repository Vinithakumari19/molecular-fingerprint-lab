import type { HTMLAttributes, ReactNode } from 'react'

type CardVariant = 'default' | 'elevated' | 'interactive'

interface GlassCardProps extends HTMLAttributes<HTMLDivElement> {
  variant?: CardVariant
  children: ReactNode
}

const CARD_VARIANTS: Record<CardVariant, string> = {
  default: 'glass-panel rounded-2xl',
  elevated: 'glass-panel-elevated rounded-2xl',
  interactive:
    'glass-panel rounded-2xl transition-all duration-200 hover:border-cyan-400/35 hover:-translate-y-0.5 hover:shadow-[0_20px_44px_-20px_rgba(34,211,238,0.22)]',
}

export function GlassCard({
  variant = 'default',
  className = '',
  children,
  ...rest
}: GlassCardProps) {
  return (
    <div className={`${CARD_VARIANTS[variant]} ${className}`} {...rest}>
      {children}
    </div>
  )
}

interface MetricCardProps {
  label: string
  value: string | number
  unit?: string
  hint?: string
  icon?: ReactNode
  accent?: 'cyan' | 'teal' | 'violet' | 'amber'
}

const ACCENT_RING: Record<NonNullable<MetricCardProps['accent']>, string> = {
  cyan: 'text-cyan-300 bg-cyan-500/10 border-cyan-400/25',
  teal: 'text-teal-300 bg-teal-500/10 border-teal-400/25',
  violet: 'text-violet-300 bg-violet-500/10 border-violet-400/25',
  amber: 'text-amber-300 bg-amber-500/10 border-amber-400/25',
}

export function MetricCard({
  label,
  value,
  unit,
  hint,
  icon,
  accent = 'cyan',
}: MetricCardProps) {
  return (
    <GlassCard className="p-5 flex flex-col justify-between gap-3">
      <div className="flex items-start justify-between gap-3">
        <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
          {label}
        </span>
        {icon && (
          <div className={`p-2 rounded-xl border ${ACCENT_RING[accent]}`}>
            {icon}
          </div>
        )}
      </div>

      <div className="flex items-baseline gap-2">
        <span className="font-mono-sci text-3xl font-semibold text-slate-50">
          {value}
        </span>
        {unit && <span className="text-xs font-mono-sci text-slate-400">{unit}</span>}
      </div>

      {hint && <p className="text-xs text-slate-400 leading-relaxed">{hint}</p>}
    </GlassCard>
  )
}
