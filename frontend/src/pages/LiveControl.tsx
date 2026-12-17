import React, { useState } from 'react'
import { useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Activity, AlertTriangle, ArrowRight, CheckCircle2, Lock, UserCheck } from 'lucide-react'
import { api } from '../services/api'
import { Badge, Card } from '../components/ui/Card'

export const LiveControl: React.FC = () => {
  const { eventId = '' } = useParams()
  const queryClient = useQueryClient()
  const [scenarioType, setScenarioType] = useState<'UNEXPECTED_FAMILY' | 'ADDITIONAL_WHEELCHAIR' | 'HEATER_FAILURE' | 'TABLE_UNAVAILABLE' | 'FAMILY_CANCELLATION'>('UNEXPECTED_FAMILY')
  const [guestCount, setGuestCount] = useState(4)
  const [familyName, setFamilyName] = useState('Mehra-Arrival')
  const [zoneId, setZoneId] = useState('H1')
  const [tableId, setTableId] = useState('T01')
  const [previewData, setPreviewData] = useState<Awaited<ReturnType<typeof api.previewRecovery>> | null>(null)
  const [statusMessage, setStatusMessage] = useState<string | null>(null)
  const [searchGuest, setSearchGuest] = useState('')

  const { data: dash } = useQuery({
    queryKey: ['event', eventId],
    queryFn: () => api.getEventDashboard(eventId),
    enabled: Boolean(eventId),
  })

  const { data: guests = [] } = useQuery({
    queryKey: ['guests', eventId],
    queryFn: () => api.getGuests(eventId),
    enabled: Boolean(eventId),
  })

  const buildScenario = () => {
    const id = `LIVE-${Date.now()}`
    if (scenarioType === 'UNEXPECTED_FAMILY') {
      return {
        scenarioId: id,
        type: 'UNEXPECTED_FAMILY',
        name: `Unexpected family of ${guestCount} (${familyName})`,
        params: { guestCount, familyName },
      }
    }
    if (scenarioType === 'ADDITIONAL_WHEELCHAIR') {
      return {
        scenarioId: id,
        type: 'ADDITIONAL_WHEELCHAIR',
        name: 'Additional wheelchair guest + caregiver',
        params: { wheelchairCount: 1, withCaregiver: true },
      }
    }
    if (scenarioType === 'HEATER_FAILURE') {
      return {
        scenarioId: id,
        type: 'HEATER_FAILURE',
        name: `Heater ${zoneId} unavailable`,
        params: { zoneId },
      }
    }
    if (scenarioType === 'TABLE_UNAVAILABLE') {
      return {
        scenarioId: id,
        type: 'TABLE_UNAVAILABLE',
        name: `Table ${tableId} unavailable`,
        params: { tableId },
      }
    }
    return {
      scenarioId: id,
      type: 'FAMILY_CANCELLATION',
      name: 'Family cancellation',
      params: { cancelCount: 5 },
    }
  }

  const previewMut = useMutation({
    mutationFn: () => api.previewRecovery(eventId, buildScenario()),
    onSuccess: (data) => {
      setPreviewData(data)
      setStatusMessage(null)
    },
  })

  const commitMut = useMutation({
    mutationFn: () => {
      if (!previewData) throw new Error('Preview recovery first.')
      return api.commitRecovery(eventId, buildScenario(), previewData.eventVersion)
    },
    onSuccess: (res) => {
      setPreviewData(null)
      setStatusMessage(`Committed recovery plan ${res.plan.planId} (version ${res.event.version}) with ${res.movedGuests} relocation(s).`)
      queryClient.invalidateQueries({ queryKey: ['event', eventId] })
      queryClient.invalidateQueries({ queryKey: ['guests', eventId] })
    },
  })

  const checkInMut = useMutation({
    mutationFn: (guestId: string) => api.checkInGuest(eventId, guestId, true),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['guests', eventId] })
      queryClient.invalidateQueries({ queryKey: ['event', eventId] })
    },
  })

  const filteredGuests = guests
    .filter((g) => {
      const q = searchGuest.trim().toLowerCase()
      if (!q) return true
      return g.name.toLowerCase().includes(q) || g.guestId.toLowerCase().includes(q)
    })
    .slice(0, 30)

  return (
    <div className="space-y-6">
      <Card className="flex flex-wrap items-center justify-between gap-4 p-5">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-burgundy/10 p-2.5 text-burgundy">
            <Activity className="h-6 w-6" />
          </div>
          <div>
            <h2 className="font-serif text-xl font-bold text-burgundy">Live Wedding Control</h2>
            <p className="text-xs text-charcoal/70">
              Check in arriving guests (locking their seats) and preview minimum-disruption recovery before committing.
            </p>
          </div>
        </div>
        {dash && (
          <Badge variant="gold">
            Event Version v{dash.event.version} (Optimistic Locking Active)
          </Badge>
        )}
      </Card>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Live Disruption Trigger & Recovery Preview */}
        <Card className="space-y-4 p-5 lg:col-span-7">
          <h3 className="font-serif text-base font-semibold text-burgundy">
            Live Disruption & Minimum-Disruption Recovery
          </h3>

          <div className="grid gap-3 sm:grid-cols-2 text-xs">
            <div>
              <label className="mb-1 block font-medium">Disruption Event</label>
              <select
                value={scenarioType}
                onChange={(e) => {
                  setScenarioType(e.target.value as typeof scenarioType)
                  setPreviewData(null)
                }}
                className="w-full rounded-lg border border-gold/40 bg-ivory/40 px-3 py-2"
              >
                <option value="UNEXPECTED_FAMILY">Additional Family Arrives</option>
                <option value="ADDITIONAL_WHEELCHAIR">Additional Wheelchair Guest Arrives</option>
                <option value="HEATER_FAILURE">Heater Becomes Unavailable</option>
                <option value="TABLE_UNAVAILABLE">Table Becomes Unavailable</option>
                <option value="FAMILY_CANCELLATION">Family Cancels</option>
              </select>
            </div>

            {scenarioType === 'UNEXPECTED_FAMILY' && (
              <>
                <div>
                  <label className="mb-1 block font-medium">Number of Guests</label>
                  <input
                    type="number"
                    min={1}
                    max={12}
                    value={guestCount}
                    onChange={(e) => setGuestCount(Number(e.target.value))}
                    className="w-full rounded-lg border border-gold/40 px-3 py-2"
                  />
                </div>
                <div className="sm:col-span-2">
                  <label className="mb-1 block font-medium">Family Name</label>
                  <input
                    type="text"
                    value={familyName}
                    onChange={(e) => setFamilyName(e.target.value)}
                    className="w-full rounded-lg border border-gold/40 px-3 py-2"
                  />
                </div>
              </>
            )}

            {scenarioType === 'HEATER_FAILURE' && (
              <div>
                <label className="mb-1 block font-medium">Warm Zone ID</label>
                <select
                  value={zoneId}
                  onChange={(e) => setZoneId(e.target.value)}
                  className="w-full rounded-lg border border-gold/40 px-3 py-2"
                >
                  {(dash?.venue.warmZones || []).map((z) => (
                    <option key={z.zoneId} value={z.zoneId}>
                      {z.zoneId} — {z.name}
                    </option>
                  ))}
                </select>
              </div>
            )}

            {scenarioType === 'TABLE_UNAVAILABLE' && (
              <div>
                <label className="mb-1 block font-medium">Table ID</label>
                <select
                  value={tableId}
                  onChange={(e) => setTableId(e.target.value)}
                  className="w-full rounded-lg border border-gold/40 px-3 py-2"
                >
                  {(dash?.venue.tables || []).filter((t) => t.available).map((t) => (
                    <option key={t.tableId} value={t.tableId}>
                      {t.tableId}
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>

          <button
            type="button"
            onClick={() => previewMut.mutate()}
            disabled={previewMut.isPending || !dash?.activePlan}
            className="inline-flex items-center gap-2 rounded-lg bg-burgundy px-4 py-2 text-xs font-semibold text-ivory hover:bg-burgundy-dark disabled:opacity-50"
          >
            {previewMut.isPending ? 'Computing Repair...' : 'Preview Recovery Proposal'}
          </button>

          {previewMut.isError && (
            <div className="rounded-lg border border-critical/30 bg-critical/10 p-3 text-xs text-critical">
              {String(previewMut.error)}
            </div>
          )}

          {statusMessage && (
            <div className="flex items-center gap-2 rounded-lg border border-emerald-brand/30 bg-emerald-brand/10 p-3 text-xs text-emerald-brand">
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              <span>{statusMessage}</span>
            </div>
          )}

          {previewData && (
            <div className="space-y-3 rounded-xl border border-gold/40 bg-ivory/70 p-4 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-burgundy">
                  Recovery Preview (Based on Event v{previewData.eventVersion})
                </span>
                <Badge variant={previewData.validationPassed ? 'emerald' : 'critical'}>
                  {previewData.solverStatus} • {previewData.validationPassed ? 'Validated 9/9' : 'Failed'}
                </Badge>
              </div>

              <div className="grid grid-cols-3 gap-2">
                <div className="rounded bg-white p-2.5">
                  <div className="text-[11px] text-charcoal/65">Guests Relocated</div>
                  <div className="font-serif text-lg font-bold text-burgundy">
                    {previewData.movedGuests ?? '—'}
                  </div>
                </div>
                <div className="rounded bg-white p-2.5">
                  <div className="text-[11px] text-charcoal/65">Locked Guests Moved</div>
                  <div className="font-serif text-lg font-bold text-emerald-brand">
                    {previewData.lockedGuestsMoved}
                  </div>
                </div>
                <div className="rounded bg-white p-2.5">
                  <div className="text-[11px] text-charcoal/65">New Guests Seated</div>
                  <div className="font-serif text-lg font-bold text-gold-dark">
                    {previewData.newGuestsAccommodated}
                  </div>
                </div>
              </div>

              {previewData.failureReason && (
                <div className="flex items-start gap-2 rounded bg-critical/10 p-2.5 text-critical">
                  <AlertTriangle className="h-4 w-4 shrink-0" />
                  <div>
                    <div>{previewData.failureReason}</div>
                    {previewData.overflowSuggestion && (
                      <div className="mt-1 text-charcoal">{previewData.overflowSuggestion}</div>
                    )}
                  </div>
                </div>
              )}

              {previewData.relocations.length > 0 && (
                <div className="max-h-40 space-y-1 overflow-y-auto rounded bg-white p-2.5">
                  {previewData.relocations.map((r) => (
                    <div key={r.guestId} className="flex items-center justify-between text-[11px]">
                      <span className="font-medium">{r.guestName}</span>
                      <span className="inline-flex items-center gap-1 font-mono text-burgundy">
                        {r.fromTableId} <ArrowRight className="h-3 w-3" /> {r.toTableId}
                      </span>
                    </div>
                  ))}
                </div>
              )}

              {commitMut.isError && (
                <div className="rounded bg-critical/10 p-2 text-critical">{String(commitMut.error)}</div>
              )}

              {previewData.validationPassed && (
                <button
                  type="button"
                  onClick={() => commitMut.mutate()}
                  disabled={commitMut.isPending}
                  className="w-full rounded-lg bg-emerald-brand py-2.5 text-xs font-semibold text-white hover:opacity-90"
                >
                  {commitMut.isPending ? 'Committing...' : 'Approve & Commit Seating Update'}
                </button>
              )}
            </div>
          )}
        </Card>

        {/* Guest Check-In & Seat Locking */}
        <Card className="space-y-3 p-5 lg:col-span-5">
          <h3 className="font-serif text-base font-semibold text-burgundy">
            Guest Check-In & Seat Locking
          </h3>
          <input
            type="text"
            placeholder="Find arriving guest..."
            value={searchGuest}
            onChange={(e) => setSearchGuest(e.target.value)}
            className="w-full rounded-lg border border-gold/40 bg-ivory/40 px-3 py-1.5 text-xs"
          />
          <div className="max-h-96 divide-y divide-gold/15 overflow-y-auto">
            {filteredGuests.map((g) => (
              <div key={g.guestId} className="flex items-center justify-between py-2 text-xs">
                <div>
                  <div className="font-medium text-charcoal">{g.name}</div>
                  <div className="text-[11px] text-charcoal/65">
                    {g.guestId} • {g.assignedTableId || 'Unassigned'}
                  </div>
                </div>
                {g.checkedIn ? (
                  <Badge variant="emerald">
                    <Lock className="h-3 w-3" /> Checked In & Locked
                  </Badge>
                ) : (
                  <button
                    type="button"
                    onClick={() => checkInMut.mutate(g.guestId)}
                    className="inline-flex items-center gap-1 rounded-md border border-burgundy/40 px-2.5 py-1 text-[11px] font-semibold text-burgundy hover:bg-burgundy hover:text-ivory"
                  >
                    <UserCheck className="h-3 w-3" /> Check In
                  </button>
                )}
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  )
}
