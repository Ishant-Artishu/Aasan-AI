import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useMutation, useQuery } from '@tanstack/react-query'
import { motion } from 'motion/react'
import {
  ArrowRight,
  Award,
  CheckCircle2,
  Flame,
  PlusCircle,
  ShieldCheck,
  Sparkles,
  Users,
} from 'lucide-react'
import { api } from '../services/api'
import { Badge, Card } from '../components/ui/Card'

export const LandingPage: React.FC = () => {
  const navigate = useNavigate()
  const [disrupted, setDisrupted] = useState(false)
  const [newName, setNewName] = useState('')
  const [newDate, setNewDate] = useState('2026-12-20')

  useEffect(() => {
    const id = setInterval(() => setDisrupted((d) => !d), 3200)
    return () => clearInterval(id)
  }, [])

  const { data: events = [] } = useQuery({
    queryKey: ['events'],
    queryFn: api.listEvents,
  })

  const demoMutation = useMutation({
    mutationFn: api.createDemoEvent,
    onSuccess: (ev) => {
      navigate(`/events/${ev.eventId}`)
    },
  })

  const createMutation = useMutation({
    mutationFn: () => api.createEvent(newName.trim(), newDate),
    onSuccess: (ev) => {
      navigate(`/events/${ev.eventId}`)
    },
  })

  return (
    <div className="min-h-screen bg-ivory text-charcoal">
      {/* Header */}
      <header className="border-b border-gold/30 bg-white/70 backdrop-blur-sm">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-gold bg-burgundy font-serif text-xl font-bold text-gold">
              A
            </div>
            <div>
              <span className="font-serif text-xl font-bold text-burgundy">AASAN AI</span>
              <p className="text-xs text-charcoal/65">Designed for certainty. Prepared for chaos.</p>
            </div>
          </div>
          <Badge variant="gold">RAPID Optimization • Google OR-Tools CP-SAT</Badge>
        </div>
      </header>

      {/* Hero */}
      <section className="mx-auto max-w-7xl px-6 py-12 lg:py-16">
        <div className="grid items-center gap-10 lg:grid-cols-12">
          <div className="space-y-6 lg:col-span-6">
            <Badge variant="burgundy">Shaadi Seating Solver • Resilience-First Platform</Badge>
            <h1 className="font-serif text-4xl font-bold leading-tight text-burgundy sm:text-5xl">
              Beautiful celebrations. Unbreakable seating plans.
            </h1>
            <p className="text-base leading-relaxed text-charcoal/80 sm:text-lg">
              Plan for hundreds of guests, prepare for unexpected changes and keep every celebration
              running smoothly. AASAN optimizes <strong>empty seats as well as occupied ones</strong>{' '}
              and verifies how much disruption your seating plan survives before the first guest arrives.
            </p>

            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={() => demoMutation.mutate()}
                disabled={demoMutation.isPending}
                className="inline-flex items-center gap-2 rounded-xl bg-burgundy px-6 py-3.5 text-sm font-semibold text-ivory shadow-md transition hover:bg-burgundy-dark disabled:opacity-60"
              >
                {demoMutation.isPending ? 'Loading 400-Guest Wedding...' : 'Try a 400-Guest Wedding'}
                <ArrowRight className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => setDisrupted((d) => !d)}
                className="inline-flex items-center gap-2 rounded-xl border border-gold bg-white px-5 py-3.5 text-sm font-semibold text-burgundy hover:bg-ivory-dark"
              >
                {disrupted ? 'Reset Mini Demo' : 'Simulate +4 Unexpected Guests'}
              </button>
            </div>

            {demoMutation.isError && (
              <p className="text-xs text-critical">
                Could not reach local backend API ({String(demoMutation.error)}). Ensure FastAPI is running on port 8000.
              </p>
            )}

            <div className="grid grid-cols-3 gap-3 pt-2">
              <div className="rounded-lg border border-gold/30 bg-white p-3">
                <div className="font-serif text-xl font-bold text-burgundy">400</div>
                <div className="text-xs text-charcoal/70">Confirmed Guests</div>
              </div>
              <div className="rounded-lg border border-gold/30 bg-white p-3">
                <div className="font-serif text-xl font-bold text-gold-dark">20</div>
                <div className="text-xs text-charcoal/70">Strategic Reserve</div>
              </div>
              <div className="rounded-lg border border-gold/30 bg-white p-3">
                <div className="font-serif text-xl font-bold text-emerald-brand">9 Checks</div>
                <div className="text-xs text-charcoal/70">Independent Validator</div>
              </div>
            </div>
          </div>

          {/* Miniature Animated Seating Demonstration */}
          <div className="lg:col-span-6">
            <Card className="p-6">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h2 className="font-serif text-lg font-semibold text-burgundy">
                    Two Identical Weddings — Live Preview
                  </h2>
                  <p className="text-xs text-charcoal/70">
                    Same 30 seats, same 24 guests, same sudden arrival of 4 relatives
                  </p>
                </div>
                <Badge variant={disrupted ? 'amber' : 'emerald'}>
                  {disrupted ? 'Disruption: +4 Family' : 'Pre-Event Baseline'}
                </Badge>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                {/* Conventional Plan */}
                <div className="rounded-xl border border-charcoal/15 bg-ivory/60 p-4">
                  <div className="mb-2 flex items-center justify-between text-xs font-semibold">
                    <span>Conventional Plan</span>
                    <span className={disrupted ? 'text-critical' : 'text-charcoal/60'}>
                      {disrupted ? '6 Guests Relocated' : '8/10 per table'}
                    </span>
                  </div>
                  <div className="space-y-2.5">
                    {[0, 1, 2].map((tIdx) => (
                      <div key={tIdx} className="rounded-lg border border-charcoal/10 bg-white p-2">
                        <div className="mb-1 text-[10px] font-semibold text-charcoal/60">
                          Table T{tIdx + 1} (10 seats)
                        </div>
                        <div className="flex flex-wrap gap-1">
                          {Array.from({ length: 10 }).map((_, sIdx) => {
                            const occupied = disrupted
                              ? tIdx < 2
                                ? sIdx < 10
                                : sIdx < 8
                              : sIdx < 8
                            const moved = disrupted && tIdx === 0 && sIdx >= 8
                            return (
                              <motion.span
                                key={sIdx}
                                animate={{
                                  scale: moved ? [1, 1.25, 1] : 1,
                                  backgroundColor: moved
                                    ? '#DC2626'
                                    : occupied
                                      ? '#722F37'
                                      : '#E5DEC9',
                                }}
                                transition={{ duration: 0.45 }}
                                className="h-3.5 w-3.5 rounded-full"
                              />
                            )
                          })}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                {/* AASAN RAPID Plan */}
                <div className="rounded-xl border border-gold bg-white p-4 shadow-xs">
                  <div className="mb-2 flex items-center justify-between text-xs font-semibold">
                    <span className="text-burgundy">AASAN RAPID Plan</span>
                    <span className="text-emerald-brand">
                      {disrupted ? '0 Guests Relocated!' : '6-seat Reserve Pocket'}
                    </span>
                  </div>
                  <div className="space-y-2.5">
                    {[0, 1, 2].map((tIdx) => (
                      <div key={tIdx} className="rounded-lg border border-gold/40 bg-ivory/40 p-2">
                        <div className="mb-1 text-[10px] font-semibold text-burgundy/80">
                          Table T{tIdx + 1} {tIdx === 2 ? '(Reserve Pocket)' : ''}
                        </div>
                        <div className="flex flex-wrap gap-1">
                          {Array.from({ length: 10 }).map((_, sIdx) => {
                            const baseOcc = tIdx < 2 ? true : sIdx < 4
                            const newArr = disrupted && tIdx === 2 && sIdx >= 4 && sIdx < 8
                            const color = newArr
                              ? '#15803D'
                              : baseOcc
                                ? '#722F37'
                                : '#C5A059'
                            return (
                              <motion.span
                                key={sIdx}
                                animate={{
                                  scale: newArr ? [1, 1.3, 1] : 1,
                                  backgroundColor: color,
                                }}
                                transition={{ duration: 0.45 }}
                                className="h-3.5 w-3.5 rounded-full"
                              />
                            )
                          })}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </Card>
          </div>
        </div>

        {/* Core Pillars */}
        <div className="mt-12 grid gap-4 md:grid-cols-4">
          <Card className="p-5">
            <ShieldCheck className="mb-2 h-6 w-6 text-burgundy" />
            <h3 className="font-serif text-base font-semibold text-burgundy">RAPID Optimization</h3>
            <p className="mt-1 text-xs leading-relaxed text-charcoal/75">
              Evaluates multiple Adaptive Seating Reserve strategies against explicit disruption scenarios using Google OR-Tools CP-SAT.
            </p>
          </Card>
          <Card className="p-5">
            <Flame className="mb-2 h-6 w-6 text-amber-brand" />
            <h3 className="font-serif text-base font-semibold text-burgundy">Winter & Accessibility</h3>
            <p className="mt-1 text-xs leading-relaxed text-charcoal/75">
              Enforces wheelchair positions, adjacent caregivers, warm-zone comfort, draught avoidance, and mandatory guest separations.
            </p>
          </Card>
          <Card className="p-5">
            <Award className="mb-2 h-6 w-6 text-gold-dark" />
            <h3 className="font-serif text-base font-semibold text-burgundy">Resilience Certificate</h3>
            <p className="mt-1 text-xs leading-relaxed text-charcoal/75">
              Independently verifies every plan with 9 invariants and issues a version-bound Resilience Contract report.
            </p>
          </Card>
          <Card className="p-5">
            <Sparkles className="mb-2 h-6 w-6 text-emerald-brand" />
            <h3 className="font-serif text-base font-semibold text-burgundy">Hinglish AI Coordinator</h3>
            <p className="mt-1 text-xs leading-relaxed text-charcoal/75">
              Translates informal English/Hindi/Hinglish organizer notes into schema-validated proposals with strict guardrails.
            </p>
          </Card>
        </div>

        {/* Custom Event & Existing Events */}
        <div className="mt-10 grid gap-6 lg:grid-cols-12">
          <Card className="p-6 lg:col-span-5">
            <h3 className="font-serif text-lg font-semibold text-burgundy">Create Custom Wedding Event</h3>
            <p className="mt-1 text-xs text-charcoal/70">
              Start a fresh event and import your own CSV guest list & venue layout.
            </p>
            <div className="mt-4 space-y-3">
              <input
                type="text"
                placeholder="Event name (e.g., Kapoor-Mehta Reception)"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                className="w-full rounded-lg border border-gold/40 bg-ivory/50 px-3 py-2 text-sm focus:border-burgundy focus:outline-none"
              />
              <input
                type="date"
                value={newDate}
                onChange={(e) => setNewDate(e.target.value)}
                className="w-full rounded-lg border border-gold/40 bg-ivory/50 px-3 py-2 text-sm focus:border-burgundy focus:outline-none"
              />
              <button
                type="button"
                disabled={!newName.trim() || createMutation.isPending}
                onClick={() => createMutation.mutate()}
                className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-gold py-2.5 text-sm font-semibold text-charcoal hover:bg-gold-light disabled:opacity-50"
              >
                <PlusCircle className="h-4 w-4" />
                Create Wedding Event
              </button>
            </div>
          </Card>

          <Card className="p-6 lg:col-span-7">
            <h3 className="font-serif text-lg font-semibold text-burgundy">Recent Events</h3>
            {events.length === 0 ? (
              <p className="mt-3 text-sm text-charcoal/65">
                No saved events yet. Click <strong>Try a 400-Guest Wedding</strong> above to launch the full synthetic demonstration.
              </p>
            ) : (
              <div className="mt-3 divide-y divide-gold/20">
                {events.map((ev) => (
                  <div key={ev.eventId} className="flex items-center justify-between py-3">
                    <div>
                      <div className="flex items-center gap-2 font-medium text-charcoal">
                        <Users className="h-4 w-4 text-burgundy" />
                        {ev.eventName}
                        {ev.isDemo && <Badge variant="gold">Demo</Badge>}
                      </div>
                      <div className="text-xs text-charcoal/65">
                        {ev.eventDate} • Version {ev.version} • {ev.activePlanId ? 'Active Plan Ready' : 'No Plan Generated'}
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => navigate(`/events/${ev.eventId}`)}
                      className="inline-flex items-center gap-1 rounded-lg border border-burgundy/30 px-3 py-1.5 text-xs font-semibold text-burgundy hover:bg-burgundy hover:text-ivory"
                    >
                      Open <CheckCircle2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      </section>
    </div>
  )
}
