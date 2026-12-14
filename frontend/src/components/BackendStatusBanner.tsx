import { RefreshCw, ServerOff } from 'lucide-react'
import type { BackendConnectionState } from './layout/AppShell'
import { Button, GlassCard } from './ui'

interface BackendStatusBannerProps {
  backendStatus: BackendConnectionState
  error: string | null
  onRetry: () => void
}

export function BackendStatusBanner({
  backendStatus,
  error,
  onRetry,
}: BackendStatusBannerProps) {
  if (backendStatus !== 'offline') return null

  return (
    <GlassCard className="mb-5 p-4 break-words border border-rose-400/30 bg-rose-950/20 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
      <div className="flex items-start gap-3">
        <div className="p-2 rounded-xl bg-rose-500/15 border border-rose-400/30 text-rose-300 shrink-0">
          <ServerOff className="w-4 h-4" />
        </div>
        <div className="space-y-1">
          <p className="text-sm font-medium text-rose-100">
            Registry unavailable
          </p>
          <p className="text-xs text-rose-200/80 leading-relaxed">
            {error ?? 'Could not connect to the backend registry.'} Start it from the
            project root with{' '}
            <code className="px-1.5 py-0.5 rounded bg-slate-900/90 text-cyan-300 font-mono-sci">
              .\.venv\Scripts\python.exe -m uvicorn backend.app:app --reload
            </code>
          </p>
        </div>
      </div>

      <Button
        size="sm"
        variant="secondary"
        onClick={onRetry}
        leftIcon={<RefreshCw className="w-3.5 h-3.5" />}
        className="shrink-0"
      >
        Retry Connection
      </Button>
    </GlassCard>
  )
}
