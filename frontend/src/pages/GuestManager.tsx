import React, { useMemo, useState } from 'react'
import { useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Lock, Plus, Search, Trash2, Unlock, Upload } from 'lucide-react'
import { api } from '../services/api'
import type { Constraint, Guest } from '../types/aasaan'
import { Badge, Card } from '../components/ui/Card'

export const GuestManager: React.FC = () => {
  const { eventId = '' } = useParams()
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [familyFilter, setFamilyFilter] = useState('ALL')
  const [showCsvModal, setShowCsvModal] = useState(false)
  const [csvText, setCsvText] = useState('')
  const [showAddGuest, setShowAddGuest] = useState(false)
  const [newGuest, setNewGuest] = useState({
    guestId: '',
    name: '',
    familyId: 'FAM-NEW',
    accessibilityRequired: false,
    warmthPreference: 'NONE' as Guest['warmthPreference'],
  })
  const [newConstraint, setNewConstraint] = useState({
    type: 'SEPARATION' as Constraint['type'],
    guestA: '',
    guestB: '',
    description: '',
  })

  const { data: guests = [], isLoading } = useQuery({
    queryKey: ['guests', eventId],
    queryFn: () => api.getGuests(eventId),
    enabled: Boolean(eventId),
  })

  const { data: constraints = [] } = useQuery({
    queryKey: ['constraints', eventId],
    queryFn: () => api.getConstraints(eventId),
    enabled: Boolean(eventId),
  })

  const families = useMemo(
    () => ['ALL', ...Array.from(new Set(guests.map((g) => g.familyId))).sort()],
    [guests]
  )

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase()
    return guests.filter((g) => {
      if (familyFilter !== 'ALL' && g.familyId !== familyFilter) return false
      if (!q) return true
      return (
        g.guestId.toLowerCase().includes(q) ||
        g.name.toLowerCase().includes(q) ||
        g.familyId.toLowerCase().includes(q)
      )
    })
  }, [guests, search, familyFilter])

  const updateGuestMut = useMutation({
    mutationFn: ({ guestId, patch }: { guestId: string; patch: Partial<Guest> }) =>
      api.updateGuest(eventId, guestId, patch),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['guests', eventId] })
      queryClient.invalidateQueries({ queryKey: ['event', eventId] })
    },
  })

  const importMut = useMutation({
    mutationFn: () => api.importGuestsCsv(eventId, csvText, true),
    onSuccess: () => {
      setShowCsvModal(false)
      setCsvText('')
      queryClient.invalidateQueries({ queryKey: ['guests', eventId] })
      queryClient.invalidateQueries({ queryKey: ['event', eventId] })
    },
  })

  const addGuestMut = useMutation({
    mutationFn: () =>
      api.addGuests(eventId, [
        {
          ...newGuest,
          guestId: newGuest.guestId || `G${Date.now().toString().slice(-4)}`,
          rsvpStatus: 'CONFIRMED',
        },
      ]),
    onSuccess: () => {
      setShowAddGuest(false)
      queryClient.invalidateQueries({ queryKey: ['guests', eventId] })
      queryClient.invalidateQueries({ queryKey: ['event', eventId] })
    },
  })

  const addConstraintMut = useMutation({
    mutationFn: () =>
      api.addConstraint(eventId, {
        constraintId: `CONS-${Date.now()}`,
        type: newConstraint.type,
        guestIds: [newConstraint.guestA, newConstraint.guestB].filter(Boolean),
        hard: true,
        weight: 20,
        description: newConstraint.description || `${newConstraint.type} between ${newConstraint.guestA} & ${newConstraint.guestB}`,
      }),
    onSuccess: () => {
      setNewConstraint({ type: 'SEPARATION', guestA: '', guestB: '', description: '' })
      queryClient.invalidateQueries({ queryKey: ['constraints', eventId] })
      queryClient.invalidateQueries({ queryKey: ['event', eventId] })
    },
  })

  const deleteConstraintMut = useMutation({
    mutationFn: (cid: string) => api.deleteConstraint(eventId, cid),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['constraints', eventId] })
      queryClient.invalidateQueries({ queryKey: ['event', eventId] })
    },
  })

  return (
    <div className="space-y-6">
      {/* Header Controls */}
      <Card className="flex flex-wrap items-center justify-between gap-3 p-4">
        <div className="flex flex-wrap items-center gap-3">
          <div className="relative">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-charcoal/50" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search guest ID, name, family..."
              className="w-64 rounded-lg border border-gold/40 bg-ivory/40 pl-9 pr-3 py-1.5 text-sm focus:border-burgundy focus:outline-none"
            />
          </div>
          <select
            value={familyFilter}
            onChange={(e) => setFamilyFilter(e.target.value)}
            className="rounded-lg border border-gold/40 bg-white px-3 py-1.5 text-sm"
          >
            {families.map((f) => (
              <option key={f} value={f}>
                {f === 'ALL' ? `All Families (${guests.length})` : f}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setShowCsvModal(true)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-gold bg-white px-3.5 py-1.5 text-xs font-semibold text-burgundy hover:bg-ivory-dark"
          >
            <Upload className="h-3.5 w-3.5" /> Bulk CSV Import
          </button>
          <button
            type="button"
            onClick={() => setShowAddGuest(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-burgundy px-3.5 py-1.5 text-xs font-semibold text-ivory hover:bg-burgundy-dark"
          >
            <Plus className="h-3.5 w-3.5" /> Add Guest
          </button>
        </div>
      </Card>

      {/* Guest List Table */}
      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-gold/30 bg-ivory text-[11px] font-semibold uppercase tracking-wide text-burgundy">
              <tr>
                <th className="px-4 py-3">Guest ID</th>
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Family</th>
                <th className="px-4 py-3">RSVP</th>
                <th className="px-4 py-3">Accessibility</th>
                <th className="px-4 py-3">Warmth</th>
                <th className="px-4 py-3">Table</th>
                <th className="px-4 py-3">Relationships</th>
                <th className="px-4 py-3 text-right">Lock</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gold/15 bg-white">
              {isLoading ? (
                <tr>
                  <td colSpan={9} className="px-4 py-8 text-center text-charcoal/60">
                    Loading guests...
                  </td>
                </tr>
              ) : (
                filtered.slice(0, 120).map((g) => (
                  <tr key={g.guestId} className="hover:bg-ivory/40">
                    <td className="px-4 py-2.5 font-mono font-semibold text-burgundy">{g.guestId}</td>
                    <td className="px-4 py-2.5 font-medium text-charcoal">
                      {g.name} {g.isVip && <Badge variant="gold">VIP</Badge>}
                    </td>
                    <td className="px-4 py-2.5 text-charcoal/75">{g.familyId}</td>
                    <td className="px-4 py-2.5">
                      <Badge
                        variant={
                          g.rsvpStatus === 'CONFIRMED'
                            ? 'emerald'
                            : g.rsvpStatus === 'CANCELLED'
                              ? 'critical'
                              : 'amber'
                        }
                      >
                        {g.rsvpStatus}
                      </Badge>
                    </td>
                    <td className="px-4 py-2.5">
                      {g.accessibilityRequired ? (
                        <Badge variant="emerald">Wheelchair</Badge>
                      ) : (
                        <span className="text-charcoal/45">Standard</span>
                      )}
                    </td>
                    <td className="px-4 py-2.5">
                      {g.warmthPreference === 'HIGH' ? (
                        <Badge variant="amber">{g.mandatoryThermal ? 'Mandatory Warm' : 'Warm High'}</Badge>
                      ) : (
                        <span className="text-charcoal/45">—</span>
                      )}
                    </td>
                    <td className="px-4 py-2.5 font-mono">
                      {g.assignedTableId ? (
                        <Badge variant="burgundy">
                          {g.assignedTableId}
                          {g.assignedSeatIndex !== null ? ` #${g.assignedSeatIndex + 1}` : ''}
                        </Badge>
                      ) : (
                        '—'
                      )}
                    </td>
                    <td className="px-4 py-2.5 text-[11px] text-charcoal/70">
                      {g.caregiverId && <div>Caregiver: {g.caregiverId}</div>}
                      {g.mustNotSitWith.length > 0 && (
                        <div className="text-critical">Avoid: {g.mustNotSitWith.join(', ')}</div>
                      )}
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <button
                        type="button"
                        onClick={() =>
                          updateGuestMut.mutate({
                            guestId: g.guestId,
                            patch: { locked: !g.locked },
                          })
                        }
                        title={g.locked ? 'Unlock assignment' : 'Lock assignment'}
                        className={`rounded p-1 ${
                          g.locked
                            ? 'bg-burgundy text-ivory'
                            : 'border border-gold/40 text-charcoal/60 hover:bg-ivory-dark'
                        }`}
                      >
                        {g.locked ? <Lock className="h-3.5 w-3.5" /> : <Unlock className="h-3.5 w-3.5" />}
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
        {filtered.length > 120 && (
          <div className="border-t border-gold/20 bg-ivory px-4 py-2 text-xs text-charcoal/70">
            Showing first 120 of {filtered.length} matching guests. Use search or family filter to narrow down.
          </div>
        )}
      </Card>

      {/* Custom Constraints Editor */}
      <Card className="p-5">
        <h3 className="font-serif text-base font-semibold text-burgundy">Explicit Guest Constraints</h3>
        <div className="mt-3 grid gap-3 sm:grid-cols-5">
          <select
            value={newConstraint.type}
            onChange={(e) => setNewConstraint((p) => ({ ...p, type: e.target.value as Constraint['type'] }))}
            className="rounded-lg border border-gold/40 bg-ivory/40 px-3 py-2 text-xs"
          >
            <option value="SEPARATION">Must Not Sit Together</option>
            <option value="GROUPING">Must Sit Together</option>
            <option value="CAREGIVER">Caregiver Pair</option>
          </select>
          <input
            type="text"
            placeholder="Guest A ID (e.g. G001)"
            value={newConstraint.guestA}
            onChange={(e) => setNewConstraint((p) => ({ ...p, guestA: e.target.value }))}
            className="rounded-lg border border-gold/40 bg-ivory/40 px-3 py-2 text-xs"
          />
          <input
            type="text"
            placeholder="Guest B ID (e.g. G045)"
            value={newConstraint.guestB}
            onChange={(e) => setNewConstraint((p) => ({ ...p, guestB: e.target.value }))}
            className="rounded-lg border border-gold/40 bg-ivory/40 px-3 py-2 text-xs"
          />
          <input
            type="text"
            placeholder="Note / reason"
            value={newConstraint.description}
            onChange={(e) => setNewConstraint((p) => ({ ...p, description: e.target.value }))}
            className="rounded-lg border border-gold/40 bg-ivory/40 px-3 py-2 text-xs"
          />
          <button
            type="button"
            disabled={!newConstraint.guestA || !newConstraint.guestB || addConstraintMut.isPending}
            onClick={() => addConstraintMut.mutate()}
            className="rounded-lg bg-burgundy px-3 py-2 text-xs font-semibold text-ivory hover:bg-burgundy-dark disabled:opacity-50"
          >
            Add Hard Constraint
          </button>
        </div>

        {addConstraintMut.isError && (
          <p className="mt-2 text-xs text-critical">{String(addConstraintMut.error)}</p>
        )}

        <div className="mt-4 space-y-2">
          {constraints.map((c) => (
            <div
              key={c.constraintId}
              className="flex items-center justify-between rounded-lg border border-gold/25 bg-ivory/50 px-3 py-2 text-xs"
            >
              <div>
                <Badge variant={c.type === 'SEPARATION' ? 'critical' : 'emerald'} className="mr-2">
                  {c.type}
                </Badge>
                <span className="font-mono font-semibold">{c.guestIds.join(' ↔ ')}</span>
                <span className="ml-2 text-charcoal/70">{c.description}</span>
              </div>
              <button
                type="button"
                onClick={() => deleteConstraintMut.mutate(c.constraintId)}
                className="rounded p-1 text-charcoal/50 hover:bg-critical/10 hover:text-critical"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
        </div>
      </Card>

      {/* CSV Modal */}
      {showCsvModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-charcoal/40 p-4">
          <Card className="w-full max-w-lg p-6">
            <h3 className="font-serif text-lg font-semibold text-burgundy">Bulk CSV Guest Import</h3>
            <p className="mt-1 text-xs text-charcoal/70">
              Columns: <code>guestId,name,familyId,rsvpStatus,accessibilityRequired,warmthPreference,caregiverId,mustNotSitWith</code>
            </p>
            <textarea
              rows={8}
              value={csvText}
              onChange={(e) => setCsvText(e.target.value)}
              placeholder="guestId,name,familyId,accessibilityRequired,warmthPreference&#10;G001,Rajesh Sharma,FAM-SHARMA,true,HIGH"
              className="mt-3 w-full rounded-lg border border-gold/40 bg-ivory/40 p-2.5 font-mono text-xs"
            />
            {importMut.isError && (
              <p className="mt-2 text-xs text-critical">{String(importMut.error)}</p>
            )}
            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowCsvModal(false)}
                className="rounded-lg border border-gold/40 px-4 py-2 text-xs font-medium"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => importMut.mutate()}
                disabled={!csvText.trim() || importMut.isPending}
                className="rounded-lg bg-burgundy px-4 py-2 text-xs font-semibold text-ivory"
              >
                {importMut.isPending ? 'Importing...' : 'Import Guests'}
              </button>
            </div>
          </Card>
        </div>
      )}

      {/* Add Guest Modal */}
      {showAddGuest && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-charcoal/40 p-4">
          <Card className="w-full max-w-md p-6">
            <h3 className="font-serif text-lg font-semibold text-burgundy">Add Guest</h3>
            <div className="mt-3 space-y-3 text-xs">
              <input
                type="text"
                placeholder="Guest ID (optional, auto-generated)"
                value={newGuest.guestId}
                onChange={(e) => setNewGuest((p) => ({ ...p, guestId: e.target.value }))}
                className="w-full rounded-lg border border-gold/40 px-3 py-2"
              />
              <input
                type="text"
                placeholder="Full Name"
                value={newGuest.name}
                onChange={(e) => setNewGuest((p) => ({ ...p, name: e.target.value }))}
                className="w-full rounded-lg border border-gold/40 px-3 py-2"
              />
              <input
                type="text"
                placeholder="Family ID"
                value={newGuest.familyId}
                onChange={(e) => setNewGuest((p) => ({ ...p, familyId: e.target.value }))}
                className="w-full rounded-lg border border-gold/40 px-3 py-2"
              />
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={newGuest.accessibilityRequired}
                  onChange={(e) => setNewGuest((p) => ({ ...p, accessibilityRequired: e.target.checked }))}
                />
                Requires wheelchair-accessible position
              </label>
              <select
                value={newGuest.warmthPreference}
                onChange={(e) =>
                  setNewGuest((p) => ({ ...p, warmthPreference: e.target.value as Guest['warmthPreference'] }))
                }
                className="w-full rounded-lg border border-gold/40 px-3 py-2"
              >
                <option value="NONE">Standard Thermal Zone</option>
                <option value="HIGH">High Warmth Preference (Elders/Grandparents)</option>
              </select>
            </div>
            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowAddGuest(false)}
                className="rounded-lg border border-gold/40 px-4 py-2 text-xs"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={!newGuest.name.trim() || addGuestMut.isPending}
                onClick={() => addGuestMut.mutate()}
                className="rounded-lg bg-burgundy px-4 py-2 text-xs font-semibold text-ivory"
              >
                Save Guest
              </button>
            </div>
          </Card>
        </div>
      )}
    </div>
  )
}
