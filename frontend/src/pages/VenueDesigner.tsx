import React, { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Flame, Save, Undo2 } from 'lucide-react'
import { api } from '../services/api'
import type { VenueConfig, VenueTable } from '../types/aasaan'
import { VenueCanvas } from '../components/venue/VenueCanvas'
import { Badge, Card } from '../components/ui/Card'

export const VenueDesigner: React.FC = () => {
  const { eventId = '' } = useParams()
  const queryClient = useQueryClient()
  const [draftVenue, setDraftVenue] = useState<VenueConfig | null>(null)
  const [selectedTableId, setSelectedTableId] = useState<string | null>(null)
  const [savedNotice, setSavedNotice] = useState<string | null>(null)

  const { data: dash } = useQuery({
    queryKey: ['event', eventId],
    queryFn: () => api.getEventDashboard(eventId),
    enabled: Boolean(eventId),
  })

  useEffect(() => {
    if (dash?.venue && !draftVenue) {
      setDraftVenue(structuredClone(dash.venue))
    }
  }, [dash, draftVenue])

  const saveMut = useMutation({
    mutationFn: (v: VenueConfig) => api.updateVenue(eventId, v),
    onSuccess: () => {
      setSavedNotice('Venue layout saved. Re-run optimization to refresh seating & certificate.')
      queryClient.invalidateQueries({ queryKey: ['event', eventId] })
    },
  })

  if (!draftVenue) {
    return <div className="py-12 text-center text-sm text-charcoal/70">Loading venue designer...</div>
  }

  const selectedTable = draftVenue.tables.find((t) => t.tableId === selectedTableId) || null

  const updateTable = (tableId: string, patch: Partial<VenueTable>) => {
    setSavedNotice(null)
    setDraftVenue((prev) =>
      prev
        ? {
            ...prev,
            tables: prev.tables.map((t) => (t.tableId === tableId ? { ...t, ...patch } : t)),
          }
        : prev
    )
  }

  const toggleHeater = (zoneId: string) => {
    setSavedNotice(null)
    setDraftVenue((prev) =>
      prev
        ? {
            ...prev,
            warmZones: prev.warmZones.map((z) => (z.zoneId === zoneId ? { ...z, active: !z.active } : z)),
            heaters: prev.heaters.map((h) => (h.warmZoneId === zoneId ? { ...h, active: !h.active } : h)),
          }
        : prev
    )
  }

  return (
    <div className="space-y-5">
      <Card className="flex flex-wrap items-center justify-between gap-4 p-4">
        <div>
          <h2 className="font-serif text-lg font-semibold text-burgundy">Interactive Venue Designer</h2>
          <p className="text-xs text-charcoal/70">
            Drag tables to rearrange layout, toggle heater zones, or configure wheelchair positions and draught exposure.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => dash && setDraftVenue(structuredClone(dash.venue))}
            className="inline-flex items-center gap-1.5 rounded-lg border border-gold/40 bg-white px-3 py-2 text-xs font-medium hover:bg-ivory-dark"
          >
            <Undo2 className="h-3.5 w-3.5" /> Reset
          </button>
          <button
            type="button"
            onClick={() => saveMut.mutate(draftVenue)}
            disabled={saveMut.isPending}
            className="inline-flex items-center gap-1.5 rounded-lg bg-burgundy px-4 py-2 text-xs font-semibold text-ivory hover:bg-burgundy-dark"
          >
            <Save className="h-3.5 w-3.5" /> {saveMut.isPending ? 'Saving...' : 'Save Venue Configuration'}
          </button>
        </div>
      </Card>

      {savedNotice && (
        <div className="rounded-lg border border-emerald-brand/30 bg-emerald-brand/10 px-4 py-2.5 text-xs text-emerald-brand">
          {savedNotice}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="p-4 lg:col-span-8">
          <VenueCanvas
            venue={draftVenue}
            seatAllocations={dash?.activePlan?.seatAllocations}
            selectedTableId={selectedTableId}
            onSelectTable={setSelectedTableId}
            editable
            onMoveTable={(tid, x, y) => updateTable(tid, { positionX: x, positionY: y })}
            height={560}
          />
        </Card>

        <div className="space-y-4 lg:col-span-4">
          <Card className="p-4">
            <h3 className="font-serif text-base font-semibold text-burgundy">Warm Zones & Heaters</h3>
            <div className="mt-3 space-y-2">
              {draftVenue.warmZones.map((z) => (
                <div key={z.zoneId} className="flex items-center justify-between rounded-lg border border-gold/25 bg-ivory/50 px-3 py-2 text-xs">
                  <div className="flex items-center gap-2">
                    <Flame className={`h-4 w-4 ${z.active ? 'text-amber-brand' : 'text-gray-400'}`} />
                    <div>
                      <div className="font-semibold">{z.name}</div>
                      <div className="text-[11px] text-charcoal/65">Zone {z.zoneId}</div>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => toggleHeater(z.zoneId)}
                    className={`rounded-md px-2.5 py-1 text-[11px] font-semibold ${
                      z.active ? 'bg-amber-brand/15 text-amber-brand' : 'bg-gray-200 text-gray-600'
                    }`}
                  >
                    {z.active ? 'Active' : 'Offline'}
                  </button>
                </div>
              ))}
            </div>
          </Card>

          <Card className="p-4">
            <h3 className="font-serif text-base font-semibold text-burgundy">
              {selectedTable ? `Edit ${selectedTable.tableId}` : 'Select a Table'}
            </h3>
            {!selectedTable ? (
              <p className="mt-2 text-xs text-charcoal/65">Click any table on the canvas to edit its capacity, wheelchair slots, warm zone, or availability.</p>
            ) : (
              <div className="mt-3 space-y-3 text-xs">
                <div className="flex items-center justify-between">
                  <span>Capacity</span>
                  <input
                    type="number"
                    min={1}
                    max={20}
                    value={selectedTable.capacity}
                    onChange={(e) => updateTable(selectedTable.tableId, { capacity: Number(e.target.value) })}
                    className="w-20 rounded border border-gold/40 px-2 py-1 text-right"
                  />
                </div>
                <div className="flex items-center justify-between">
                  <span>Wheelchair Positions</span>
                  <input
                    type="number"
                    min={0}
                    max={selectedTable.capacity}
                    value={selectedTable.accessiblePositions}
                    onChange={(e) =>
                      updateTable(selectedTable.tableId, {
                        accessiblePositions: Number(e.target.value),
                        accessibleSeatIndices: Array.from({ length: Number(e.target.value) }, (_, i) => i),
                      })
                    }
                    className="w-20 rounded border border-gold/40 px-2 py-1 text-right"
                  />
                </div>
                <div className="flex items-center justify-between">
                  <span>Warm Zone</span>
                  <select
                    value={selectedTable.warmZoneId || ''}
                    onChange={(e) => updateTable(selectedTable.tableId, { warmZoneId: e.target.value || null })}
                    className="rounded border border-gold/40 px-2 py-1"
                  >
                    <option value="">None</option>
                    {draftVenue.warmZones.map((z) => (
                      <option key={z.zoneId} value={z.zoneId}>
                        {z.zoneId}
                      </option>
                    ))}
                  </select>
                </div>
                <label className="flex items-center justify-between">
                  <span>Near Draught (Cold)</span>
                  <input
                    type="checkbox"
                    checked={selectedTable.nearDraught}
                    onChange={(e) => updateTable(selectedTable.tableId, { nearDraught: e.target.checked })}
                  />
                </label>
                <label className="flex items-center justify-between">
                  <span>Table Available</span>
                  <input
                    type="checkbox"
                    checked={selectedTable.available}
                    onChange={(e) => updateTable(selectedTable.tableId, { available: e.target.checked })}
                  />
                </label>
                <div className="pt-1">
                  <Badge variant="gold">
                    Position ({Math.round(selectedTable.positionX)}, {Math.round(selectedTable.positionY)})
                  </Badge>
                </div>
              </div>
            )}
          </Card>
        </div>
      </div>
    </div>
  )
}
