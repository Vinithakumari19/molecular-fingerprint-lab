import { useEffect, useState, type ReactNode } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import { AnimatePresence, motion } from 'framer-motion'
import { Menu, X } from 'lucide-react'
import { BrandLogo } from '../BrandLogo'
import { StatusBadge } from '../ui/Badge'
import { NAV_GROUPS, NAV_ITEMS } from './navigation'

export type BackendConnectionState = 'checking' | 'online' | 'offline'

interface AppShellProps {
  children: ReactNode
  backendStatus?: BackendConnectionState
  moleculesLoaded?: number | null
}

export function AppShell({
  children,
  backendStatus = 'checking',
  moleculesLoaded = null,
}: AppShellProps) {
  const [mobileOpen, setMobileOpen] = useState(false)
  const location = useLocation()

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'instant' })
  }, [location.pathname])
  const activeItem =
    NAV_ITEMS.find((item) => item.to === location.pathname) ?? NAV_ITEMS[0]

  const statusTone =
    backendStatus === 'online'
      ? 'online'
      : backendStatus === 'offline'
        ? 'offline'
        : 'info'

  const statusLabel =
    backendStatus === 'online'
      ? moleculesLoaded !== null
        ? `API Online (${moleculesLoaded} molecules)`
        : 'FastAPI Online'
      : backendStatus === 'offline'
        ? 'API Offline'
        : 'Checking API...'

  const sidebarContent = (
    <div className="flex min-h-full flex-col justify-between p-4 gap-6">
      <div className="space-y-6">
        <NavLink
          to="/"
          onClick={() => setMobileOpen(false)}
          className="block rounded-xl p-1.5 transition hover:bg-white/[0.03]"
        >
          <BrandLogo size="md" showWordmark />
        </NavLink>

        <nav aria-label="Primary Navigation" className="space-y-5">
          {NAV_GROUPS.map((group) => {
            const items = NAV_ITEMS.filter((item) => item.group === group)
            return (
              <div key={group} className="space-y-1.5">
                <div className="px-3 text-[10px] font-mono-sci uppercase tracking-[0.18em] text-slate-500">
                  {group}
                </div>
                <div className="space-y-1">
                  {items.map((item) => {
                    const Icon = item.icon
                    return (
                      <NavLink
                        key={item.to}
                        to={item.to}
                        end={item.to === '/'}
                        onClick={() => setMobileOpen(false)}
                        className={({ isActive }) =>
                          `group flex items-center justify-between gap-2.5 px-3 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 ${
                            isActive
                              ? 'bg-gradient-to-r from-cyan-500/18 via-teal-500/12 to-violet-500/10 text-cyan-200 border border-cyan-400/30 shadow-[inset_0_1px_0_rgba(103,232,249,0.12)]'
                              : 'text-slate-400 hover:text-slate-100 hover:bg-white/[0.04] border border-transparent'
                          }`
                        }
                      >
                        <span className="flex items-center gap-2.5 min-w-0">
                          <Icon className="w-4 h-4 shrink-0" />
                          <span className="truncate">{item.label}</span>
                        </span>
                        {item.badge && (
                          <span className="text-[10px] font-mono-sci px-1.5 py-0.5 rounded bg-cyan-500/15 text-cyan-300 border border-cyan-400/25">
                            {item.badge}
                          </span>
                        )}
                      </NavLink>
                    )
                  })}
                </div>
              </div>
            )
          })}
        </nav>
      </div>

      <div className="glass-panel rounded-xl p-3.5 space-y-2">
        <div className="flex flex-wrap gap-2 items-center justify-between">
          <span className="text-[11px] font-mono-sci uppercase tracking-wider text-slate-400">
            Backend Link
          </span>
          <StatusBadge tone={statusTone} pulse={backendStatus === 'online'}>
            {statusLabel}
          </StatusBadge>
        </div>
        <p className="text-[11px] text-slate-500 leading-relaxed">
          Explicit-solvent MD · Hydration fingerprints
        </p>
      </div>
    </div>
  )

  return (
    <div className="min-h-screen bg-lab-atmosphere relative flex">
      <div className="pointer-events-none fixed inset-0 bg-lab-grid opacity-70" />

      {/* Desktop persistent sidebar */}
      <aside className="hidden lg:block overflow-y-auto w-[272px] shrink-0 border-r border-slate-800/80 bg-[#050b1b]/85 backdrop-blur-xl sticky top-0 h-screen z-20">
        {sidebarContent}
      </aside>

      {/* Mobile slide-over sidebar */}
      <AnimatePresence>
        {mobileOpen && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setMobileOpen(false)}
              className="fixed inset-0 bg-black/70 backdrop-blur-xs z-40 lg:hidden"
            />
            <motion.aside
              initial={{ x: -280 }}
              animate={{ x: 0 }}
              exit={{ x: -280 }}
              transition={{ type: 'spring', stiffness: 320, damping: 32 }}
              className="fixed inset-y-0 overflow-y-auto left-0 w-[272px] bg-[#050b1b] border-r border-slate-800 z-50 lg:hidden"
            >
              <div className="flex justify-end p-2">
                <button
                  type="button"
                  onClick={() => setMobileOpen(false)}
                  aria-label="Close navigation menu"
                  className="p-2 rounded-lg text-slate-400 hover:text-white hover:bg-white/5"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>
              {sidebarContent}
            </motion.aside>
          </>
        )}
      </AnimatePresence>

      {/* Main viewport */}
      <div className="relative z-10 flex-1 min-w-0 flex flex-col">
        <header className="sticky top-0 z-20 border-b border-slate-800/80 bg-[#040814]/80 backdrop-blur-xl">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-14 flex items-center justify-between gap-4">
            <div className="flex items-center gap-3 min-w-0">
              <button
                type="button"
                onClick={() => setMobileOpen(true)}
                aria-label="Open navigation menu"
                className="lg:hidden p-2 rounded-lg text-slate-300 hover:text-white hover:bg-white/5"
              >
                <Menu className="w-5 h-5" />
              </button>
              <div className="flex items-center gap-2 text-xs font-mono-sci text-slate-400 truncate">
                <span className="text-cyan-400">MFLAB</span>
                <span>/</span>
                <span className="text-slate-200 truncate">
                  {activeItem.label}
                </span>
              </div>
            </div>

            <div className="flex items-center gap-2.5">
              <StatusBadge className="max-md:hidden!" tone="violet">
                Hydration Research Platform
              </StatusBadge>
              <div className="hidden sm:block">
                <StatusBadge
                  tone={statusTone}
                  pulse={backendStatus === 'online'}
                >
                  {statusLabel}
                </StatusBadge>
              </div>
            </div>
          </div>
        </header>

        <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8">
          <motion.div
            key={location.pathname}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.22, ease: 'easeOut' }}
          >
            {children}
          </motion.div>
        </main>
      </div>
    </div>
  )
}
