import React, { useMemo } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useMutation, useQuery } from '@tanstack/react-query'
import {
  AlertTriangle,
  Award,
  CheckCircle2,
  Flame,
  Play,
  ShieldCheck,
  Users,
  Accessibility,
} from 'lucide-react'
import { api } from '../services/api'
import { useUiStore } from '../stores/useEventStore'
import { VenueCanvas } from '../components/venue/VenueCanvas'
import { Badge, Card } from '../components/ui/Card'

export const Dashboard: React.FC = () => {
  const { eventId = '' } = useParams()
  const { selectedTableId, setSelectedTableId, setActiveJobId } = useUiStore()

  const { data: dash, isLoading } = useQuery({
    queryKey: ['event', eventId],
    queryFn: () => api.getEventDashboard(eventId),
    enabled: Boolean(eventId),
  })

  const { data: guests = [] } = useQuery({
    queryKey: ['guests', eventId],
    queryFn: () => api.getGuests(eventId),
    enabled: Boolean(eventId),
  })

  const generateMutation = useMutation({
    mutationFn: (mode: string) => api.generatePlan(eventId, mode),
    onSuccess: (job) => {
      setActiveJobId(job.jobId)
    },
  })

  const totalSeats = useMemo(
    () => (dash ? dash.venue.tables.filter((t) => t.available).reduce((s, t) => s + t.capacity, 0) : 0),
    [dash]
  )
  const reserveSeats = dash ? Math.max(0, totalSeats - dash.guestSummary.confirmed) : 0

  const selectedTable = dash?.venue.tables.find((t) => t.tableId === selectedTableId) || null
  const selectedSeats = selectedTableId && dash?.activePlan ? dash.activePlan.seatAllocations[selectedTableId] || [] : []

  if (isLoading || !dash) {
    return <div className="py-12 text-center text-sm text-charcoal/70">Loading wedding dashboard...</div>
  }

  return (
    <div className="space-y-6">
      {/* Top KPI Bar matching Section 5.2 */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wide text-charcoal/60">Guests</span>
            <Users className="h-4 w-4 text-burgundy" />
          </div>
          <div className="mt-1 font-serif text-2xl font-bold text-burgundy">
            {dash.guestSummary.confirmed} Guests
          </div>
          <div className="mt-1 text-xs text-charcoal/70">
            {dash.guestSummary.checkedIn} checked in • {dash.guestSummary.locked} locked
          </div>
        </Card>

        <Card className="p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wide text-charcoal/60">Venue Capacity</span>
            <Accessibility className="h-4 w-4 text-emerald-brand" />
          </div>
          <div className="mt-1 font-serif text-2xl font-bold text-charcoal">{totalSeats} Seats</div>
          <div className="mt-1 text-xs text-charcoal/70">
            {dash.venue.tables.filter((t) => t.available).length} active tables • {dash.guestSummary.wheelchair} wheelchair guests
          </div>
        </Card>

        <Card className="p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wide text-charcoal/60">Strategic Reserve</span>
            <Flame className="h-4 w-4 text-gold-dark" />
          </div>
          <div className="mt-1 font-serif text-2xl font-bold text-gold-dark">{reserveSeats} Reserve</div>
          <div className="mt-1 text-xs text-charcoal/70">
            {dash.guestSummary.warmthHigh} warm-zone preference guests
          </div>
        </Card>

        <Card className="p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wide text-charcoal/60">Resilience Score</span>
            <ShieldCheck className="h-4 w-4 text-emerald-brand" />
          </div>
          <div className="mt-1 font-serif text-2xl font-bold text-emerald-brand">
            {dash.activePlan?.resilienceScore !== null && dash.activePlan?.resilienceScore !== undefined
              ? `${dash.activePlan.resilienceScore}/100`
              : 'Not Run'}
          </div>
          <div className="mt-1 text-xs text-charcoal/70">
            {dash.activePlan ? dash.activePlan.strategyName : 'Generate RAPID plan below'}
          </div>
        </Card>
      </div>

      {/* Action Bar */}
      <Card className="flex flex-wrap items-center justify-between gap-4 p-4">
        <div>
          <h2 className="font-serif text-lg font-semibold text-burgundy">
            {dash.activePlan ? `Active Plan: ${dash.activePlan.strategyName}` : 'No Active Seating Plan Yet'}
          </h2>
          <p className="text-xs text-charcoal/70">
            {dash.activePlan
              ? `Solver: ${dash.activePlan.solverStatus} • Preference Cost: ${dash.activePlan.preferenceCost} • Validation: ${dash.activePlan.validationStatus}`
              : 'Run RAPID to generate reserve strategies, test all contract scenarios in parallel, and publish the strongest verified plan.'}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => generateMutation.mutate('RAPID')}
            disabled={generateMutation.isPending}
            className="inline-flex items-center gap-2 rounded-lg bg-burgundy px-4 py-2 text-xs font-semibold text-ivory hover:bg-burgundy-dark disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" />
            {generateMutation.isPending ? 'Starting...' : 'Generate RAPID Plan'}
          </button>
          <Link
            to={`/events/${eventId}/resilience`}
            className="inline-flex items-center gap-1.5 rounded-lg border border-gold bg-white px-4 py-2 text-xs font-semibold text-burgundy hover:bg-ivory-dark"
          >
            Open Resilience Lab
          </Link>
        </div>
      </Card>

      {/* Main Venue Map + Side Table Inspector */}
      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="p-4 lg:col-span-8">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="font-serif text-base font-semibold text-burgundy">
              Interactive Venue Map
            </h3>
            <span className="text-xs text-charcoal/65">Click any table to inspect seated guests & reserve slots</span>
          </div>
          <VenueCanvas
            venue={dash.venue}
            seatAllocations={dash.activePlan?.seatAllocations}
            guests={guests}
            selectedTableId={selectedTableId}
            onSelectTable={setSelectedTableId}
            height={500}
          />
        </Card>

        <div className="space-y-4 lg:col-span-4">
          <Card className="p-4">
            <h3 className="font-serif text-base font-semibold text-burgundy">
              {selectedTable ? `${selectedTable.label || selectedTable.tableId} Details` : 'Table Inspector'}
            </h3>
            {!selectedTable ? (
              <p className="mt-2 text-xs text-charcoal/65">
                Select a table on the venue canvas to inspect assigned guests, wheelchair slots, warm zone status, and strategic reserve seats.
              </p>
            ) : (
              <div className="mt-3 space-y-3">
                <div className="flex flex-wrap gap-1.5">
                  <Badge variant={selectedTable.available ? 'emerald' : 'critical'}>
                    {selectedTable.available ? 'Available' : 'Unavailable'}
                  </Badge>
                  {selectedTable.warmZoneId && (
                    <Badge variant="amber">Warm Zone {selectedTable.warmZoneId}</Badge>
                  )}
                  {selectedTable.accessiblePositions > 0 && (
                    <Badge variant="emerald">{selectedTable.accessiblePositions} Wheelchair Slots</Badge>
                  )}
                  {selectedTable.nearDraught && <Badge variant="blue">Near Draught</Badge>}
                </div>

                <div className="max-h-64 divide-y divide-gold/20 overflow-y-auto rounded-lg border border-gold/25 bg-ivory/40">
                  {selectedSeats.length === 0 ? (
                    <div className="p-3 text-xs text-charcoal/60">
                      Generate a seating plan to inspect individual seat allocations.
                    </div>
                  ) : (
                    selectedSeats.map((s) => (
                      <div key={s.seatIndex} className="flex items-center justify-between px-3 py-1.5 text-xs">
                        <div>
                          <span className="font-mono text-[11px] text-charcoal/60">#{s.seatIndex + 1}</span>{' '}
                          <span className="font-medium text-charcoal">
                            {s.guestName || (s.isAccessibleSeat ? 'Reserved Wheelchair Slot' : 'Strategic Reserve Seat')}
                          </span>
                        </div>
                        <Badge
                          variant={
                            s.guestId
                              ? s.locked
                                ? 'burgundy'
                                : 'neutral'
                              : s.isAccessibleSeat
                                ? 'emerald'
                                : 'gold'
                          }
                        >
                          {s.guestId ? (s.locked ? 'Locked' : 'Seated') : 'Reserve'}
                        </Badge>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}
          </Card>

          {/* Summary Cards matching Section 5.2 bottom panels */}
          <Card className="space-y-2.5 p-4 text-xs">
            <h3 className="font-serif text-base font-semibold text-burgundy">
              Contract & Verification Status
            </h3>
            <div className="flex items-center justify-between">
              <span className="text-charcoal/70">Max Unexpected Family</span>
              <span className="font-semibold">{dash.contract.maxUnexpectedFamilySize} guests</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-charcoal/70">Relocation Budget (K)</span>
              <span className="font-semibold">≤ {dash.contract.maxExistingGuestRelocation} moves</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-charcoal/70">Verified Scenarios</span>
              <span className="font-semibold text-emerald-brand">
                {dash.activePlan ? `${dash.activePlan.verifiedCount}/${dash.activePlan.totalScenarios}` : '—'}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-charcoal/70">Independent Validator</span>
              {dash.activePlan?.validationStatus === 'PASSED' ? (
                <span className="inline-flex items-center gap-1 font-semibold text-emerald-brand">
                  <CheckCircle2 className="h-3.5 w-3.5" /> 9/9 Passed
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 font-semibold text-amber-brand">
                  <AlertTriangle className="h-3.5 w-3.5" /> Pending
                </span>
              )}
            </div>
            {dash.latestCertificate && (
              <Link
                to={`/events/${eventId}/certificate`}
                className="mt-2 inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-gold bg-ivory px-3 py-2 font-semibold text-burgundy hover:bg-ivory-dark"
              >
                <Award className="h-4 w-4 text-gold-dark" />
                View Resilience Certificate ({dash.latestCertificate.status})
              </Link>
            )}
          </Card>
        </div>
      </div>
    </div>
  )
}
