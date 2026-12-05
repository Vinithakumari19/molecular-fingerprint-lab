import { useId } from 'react'

export type BrandLogoSize = 'sm' | 'md' | 'lg' | 'xl'

interface BrandLogoProps {
  size?: BrandLogoSize
  showWordmark?: boolean
  showTagline?: boolean
  animated?: boolean
  className?: string
}

const SIZE_MAP: Record<BrandLogoSize, number> = {
  sm: 32,
  md: 40,
  lg: 56,
  xl: 96,
}

export function BrandLogo({
  size = 'md',
  showWordmark = false,
  showTagline = false,
  animated = false,
  className = '',
}: BrandLogoProps) {
  const uid = useId().replace(/:/g, '')
  const px = SIZE_MAP[size]

  return (
    <div className={`inline-flex items-center gap-3 ${className}`}>
      <svg
        width={px}
        height={px}
        viewBox="0 0 64 64"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        role="img"
        aria-label="Molecular Fingerprint Lab Logo"
        className="shrink-0 drop-shadow-[0_0_16px_rgba(34,211,238,0.22)]"
      >
        <defs>
          <linearGradient id={`${uid}-bg`} x1="6" y1="4" x2="58" y2="60" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#0D1936" />
            <stop offset="100%" stopColor="#040814" />
          </linearGradient>
          <linearGradient id={`${uid}-arc`} x1="8" y1="10" x2="56" y2="54" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#22D3EE" />
            <stop offset="55%" stopColor="#14B8A6" />
            <stop offset="100%" stopColor="#8B5CF6" />
          </linearGradient>
          <linearGradient id={`${uid}-core`} x1="22" y1="22" x2="42" y2="42" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#67E8F9" />
            <stop offset="100%" stopColor="#8B5CF6" />
          </linearGradient>
        </defs>

        <rect
          x="2"
          y="2"
          width="60"
          height="60"
          rx="16"
          fill={`url(#${uid}-bg)`}
          stroke="rgba(56, 189, 248, 0.35)"
          strokeWidth="1.4"
        />

        {/* Fingerprint-inspired hydration orbital ridges */}
        <g className={animated ? 'origin-center animate-[spin_28s_linear_infinite]' : undefined}>
          <path
            d="M14 23 A21 21 0 0 1 48 18"
            stroke={`url(#${uid}-arc)`}
            strokeWidth="2.2"
            strokeLinecap="round"
            opacity="0.88"
          />
          <path
            d="M52 27 A21 21 0 0 1 22 50"
            stroke={`url(#${uid}-arc)`}
            strokeWidth="2.2"
            strokeLinecap="round"
            opacity="0.88"
          />
          <path
            d="M12 37 A21 21 0 0 1 11 29"
            stroke="#22D3EE"
            strokeWidth="2.2"
            strokeLinecap="round"
            opacity="0.6"
          />
        </g>

        <g className={animated ? 'origin-center animate-[spin_20s_linear_infinite_reverse]' : undefined}>
          <path
            d="M20 20 A14.5 14.5 0 0 1 44 24"
            stroke="#2DD4BF"
            strokeWidth="1.8"
            strokeLinecap="round"
            opacity="0.75"
          />
          <path
            d="M45 36 A14.5 14.5 0 0 1 19 40"
            stroke="#8B5CF6"
            strokeWidth="1.8"
            strokeLinecap="round"
            opacity="0.75"
          />
        </g>

        {/* Hydrogen-bond guides */}
        <line x1="32" y1="25" x2="44" y2="16" stroke="#67E8F9" strokeWidth="1.25" strokeDasharray="2 2.2" opacity="0.7" />
        <line x1="25" y1="36" x2="14" y2="44" stroke="#2DD4BF" strokeWidth="1.25" strokeDasharray="2 2.2" opacity="0.7" />
        <line x1="39" y1="36" x2="49" y2="45" stroke="#A78BFA" strokeWidth="1.25" strokeDasharray="2 2.2" opacity="0.7" />

        {/* Central molecular cluster */}
        <line x1="32" y1="24" x2="25" y2="36" stroke={`url(#${uid}-core)`} strokeWidth="2.4" strokeLinecap="round" />
        <line x1="32" y1="24" x2="39" y2="36" stroke={`url(#${uid}-core)`} strokeWidth="2.4" strokeLinecap="round" />
        <line x1="25" y1="36" x2="39" y2="36" stroke="#2DD4BF" strokeWidth="2.2" strokeLinecap="round" opacity="0.9" />

        <circle cx="32" cy="24" r="3.6" fill="#22D3EE" stroke="#040814" strokeWidth="1.2" />
        <circle cx="25" cy="36" r="3.1" fill="#E2E8F0" stroke="#040814" strokeWidth="1.2" />
        <circle cx="39" cy="36" r="3.1" fill="#A78BFA" stroke="#040814" strokeWidth="1.2" />

        {/* Water molecules (H2O) surrounding solute */}
        <line x1="48" y1="14" x2="44" y2="16.5" stroke="#67E8F9" strokeWidth="1.5" strokeLinecap="round" />
        <line x1="48" y1="14" x2="51.5" y2="16.5" stroke="#67E8F9" strokeWidth="1.5" strokeLinecap="round" />
        <circle cx="48" cy="14" r="2.3" fill="#22D3EE" />
        <circle cx="44" cy="16.5" r="1.2" fill="#E0F2FE" />
        <circle cx="51.5" cy="16.5" r="1.2" fill="#E0F2FE" />

        <line x1="14" y1="45" x2="11.5" y2="41.5" stroke="#2DD4BF" strokeWidth="1.5" strokeLinecap="round" />
        <line x1="14" y1="45" x2="17.5" y2="47" stroke="#2DD4BF" strokeWidth="1.5" strokeLinecap="round" />
        <circle cx="14" cy="45" r="2.3" fill="#14B8A6" />
        <circle cx="11.5" cy="41.5" r="1.2" fill="#E0F2FE" />
        <circle cx="17.5" cy="47" r="1.2" fill="#E0F2FE" />

        <line x1="50" y1="46" x2="47" y2="48.5" stroke="#A78BFA" strokeWidth="1.5" strokeLinecap="round" />
        <line x1="50" y1="46" x2="52.5" y2="42.5" stroke="#A78BFA" strokeWidth="1.5" strokeLinecap="round" />
        <circle cx="50" cy="46" r="2.3" fill="#8B5CF6" />
        <circle cx="47" cy="48.5" r="1.2" fill="#E0F2FE" />
        <circle cx="52.5" cy="42.5" r="1.2" fill="#E0F2FE" />
      </svg>

      {showWordmark && (
        <div className="min-w-0">
          <div className="font-display text-sm font-semibold tracking-tight text-slate-100 leading-tight">
            Molecular Fingerprint Lab
          </div>
          {showTagline && (
            <div className="text-[11px] text-cyan-300/80 truncate">
              Discover the Molecular Signatures Hidden in Water
            </div>
          )}
        </div>
      )}
    </div>
  )
}
