import { StudioGuide } from '../StudioGuide'
import React, { useEffect } from 'react'
import { Link, NavLink, Outlet, useParams } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Activity,
  Award,
  FlaskConical,
  LayoutDashboard,
  Map as MapIcon,
  Sparkles,
  Users,
} from 'lucide-react'
import { api } from '../../services/api'
import { useUiStore } from '../../stores/useEventStore'
import { AiCoordinatorDrawer } from '../ai/AiCoordinatorDrawer'
import { Badge } from '../ui/Card'

export const EventShell: React.FC = () => {
  const { eventId = '' } = useParams()
  const queryClient = useQueryClient()
  const { activeJobId, setActiveJobId, aiDrawerOpen, setAiDrawerOpen } = useUiStore()

  const { data: dashboard } = useQuery({
    queryKey: ['event', eventId],
    queryFn: () => api.getEventDashboard(eventId),
    enabled: Boolean(eventId),
  })

  const { data: job } = useQuery({
    queryKey: ['job', activeJobId],
    queryFn: () => api.getJob(activeJobId!),
    enabled: Boolean(activeJobId),
    refetchInterval: (query) => {
      const state = query.state.data?.state
      return state === 'COMPLETED' || state === 'FAILED' ? false : 2000
    },
  })

  useEffect(() => {
    if (job && (job.state === 'COMPLETED' || job.state === 'FAILED')) {
      queryClient.invalidateQueries({ queryKey: ['event', eventId] })
      queryClient.invalidateQueries({ queryKey: ['guests', eventId] })
      queryClient.invalidateQueries({ queryKey: ['plan-detail', eventId] })
      queryClient.invalidateQueries({ queryKey: ['certificates', eventId] })
      queryClient.invalidateQueries({ queryKey: ['comparison', eventId] })
      const timer = setTimeout(() => setActiveJobId(null), 3500)
      return () => clearTimeout(timer)
    }
  }, [job, eventId, queryClient, setActiveJobId])

  const navItems = [
    { to: `/events/${eventId}`, label: 'Dashboard', icon: LayoutDashboard, end: true },
    { to: `/events/${eventId}/guests`, label: 'Guests & Constraints', icon: Users },
    { to: `/events/${eventId}/venue`, label: 'Venue Designer', icon: MapIcon },
    { to: `/events/${eventId}/resilience`, label: 'Resilience Lab', icon: FlaskConical },
    { to: `/events/${eventId}/live`, label: 'Live Control', icon: Activity },
    { to: `/events/${eventId}/certificate`, label: 'Certificate', icon: Award },
  ]

  return (
    <div className="min-h-screen bg-ivory text-charcoal">
      {/* Top Navbar */}
      <header className="no-print sticky top-0 z-30 border-b border-gold/30 bg-burgundy text-ivory shadow-sm">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
          <div className="flex items-center gap-4">
            <Link to="/" className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-gold/60 bg-burgundy-dark font-serif text-lg font-bold text-gold">
                A
              </div>
              <div>
                <div className="font-serif text-base font-bold tracking-wide text-ivory">
                  AASAN AI
                </div>
                <div className="text-[11px] text-gold-light">Resilience-First Seating</div>
              </div>
            </Link>
            {dashboard && (
              <div className="hidden border-l border-gold/30 pl-4 md:block">
                <div className="text-sm font-semibold text-ivory">{dashboard.event.eventName}</div>
                <div className="flex items-center gap-2 text-[11px] text-ivory/75">
                  <span>Plan v{dashboard.event.version}</span>
                  <span>•</span>
                  <span>Input v{dashboard.event.inputVersion}</span>
                  {dashboard.event.isDemo && (
                    <span className="rounded bg-gold/25 px-1.5 py-0.2 text-[10px] text-gold-light">
                      SYNTHETIC DEMO
                    </span>
                  )}
                </div>
              </div>
            )}
          </div>

          <div className="flex items-center gap-2.5">
            <StudioGuide eventId={eventId} disabled={!!activeJobId} />
            {dashboard?.activePlan?.resilienceScore !== null &&
              dashboard?.activePlan?.resilienceScore !== undefined && (
                <Badge variant="gold" className="hidden sm:inline-flex bg-burgundy-dark text-gold-light border-gold/50">
                  Resilience {dashboard.activePlan.resilienceScore}%
                </Badge>
              )}
            <button
              type="button"
              onClick={() => setAiDrawerOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-gold/50 bg-gold px-3 py-1.5 text-xs font-semibold text-charcoal shadow-xs hover:bg-gold-light"
            >
              <Sparkles className="h-3.5 w-3.5" />
              AI Coordinator
            </button>
          </div>
        </div>

        {/* Navigation Tabs */}
        <nav className="mx-auto flex max-w-7xl gap-1 overflow-x-auto px-4 pb-2 sm:px-6">
          {navItems.map((item) => {
            const Icon = item.icon
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `inline-flex items-center gap-1.5 whitespace-nowrap rounded-md px-3 py-1.5 text-xs font-medium transition ${
                    isActive
                      ? 'bg-ivory text-burgundy shadow-xs'
                      : 'text-ivory/80 hover:bg-burgundy-dark hover:text-ivory'
                  }`
                }
              >
                <Icon className="h-3.5 w-3.5" />
                {item.label}
              </NavLink>
            )
          })}
        </nav>
      </header>

      {/* Async Job Computation Banner */}
      {job && (
        <div className="no-print border-b border-gold/30 bg-white px-4 py-2.5 shadow-xs">
          <div className="mx-auto flex max-w-7xl items-center justify-between gap-4">
            <div className="flex items-center gap-3 text-xs">
              <span
                className={`h-2.5 w-2.5 rounded-full ${
                  job.state === 'FAILED'
                    ? 'bg-critical'
                    : job.state === 'COMPLETED'
                      ? 'bg-emerald-brand'
                      : 'animate-pulse bg-amber-brand'
                }`}
              />
              <span className="font-semibold text-burgundy">{job.jobType}</span>
              <span className="text-charcoal/80">{job.stage}</span>
              {job.error && <span className="text-critical">{job.error}</span>}
            </div>
            <div className="flex items-center gap-2">
              <div className="h-2 w-40 overflow-hidden rounded-full bg-ivory-dark">
                <div
                  className={`h-full transition-all ${
                    job.state === 'FAILED' ? 'bg-critical' : 'bg-burgundy'
                  }`}
                  style={{ width: `${job.progress}%` }}
                />
              </div>
              <span className="w-10 text-right font-mono text-xs font-semibold">{job.progress}%</span>
            </div>
          </div>
        </div>
      )}

      {/* Main Content */}
      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        <Outlet />
      </main>

      <AiCoordinatorDrawer
        eventId={eventId}
        open={aiDrawerOpen}
        onClose={() => setAiDrawerOpen(false)}
      />
    </div>
  )
}
