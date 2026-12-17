import React, { useMemo, useState } from 'react'
import { Circle, Group, Layer, Line, Rect, Stage, Text } from 'react-konva'
import type { Guest, SeatAllocation, VenueConfig, VenueTable } from '../../types/aasaan'

interface VenueCanvasProps {
  venue: VenueConfig
  seatAllocations?: Record<string, SeatAllocation[]>
  guests?: Guest[]
  selectedTableId?: string | null
  onSelectTable?: (tableId: string) => void
  editable?: boolean
  onMoveTable?: (tableId: string, x: number, y: number) => void
  highlightedTableIds?: string[]
  conflictTableIds?: string[]
  height?: number
}

const SEAT_COLORS: Record<string, string> = {
  RESERVED: '#C5A059', // Gold - Strategically reserved
  ASSIGNED: '#722F37', // Burgundy - Assigned guest
  LOCKED: '#572229', // Deep Burgundy - Locked occupied assignment
  WHEELCHAIR_RESERVED: '#15803D', // Emerald - Wheelchair-accessible position
  AVAILABLE: '#E5DEC9',
  UNAVAILABLE: '#9CA3AF', // Grey - Unavailable seat
}

export const VenueCanvas: React.FC<VenueCanvasProps> = ({
  venue,
  seatAllocations = {},
  guests = [],
  selectedTableId,
  onSelectTable,
  editable = false,
  onMoveTable,
  highlightedTableIds = [],
  conflictTableIds = [],
  height = 560,
}) => {
  const [scale, setScale] = useState(0.76)
  const [hoveredInfo, setHoveredInfo] = useState<string | null>(null)

  const guestMap = useMemo(() => {
    const m = new Map<string, Guest>()
    for (const g of guests) m.set(g.guestId, g)
    return m
  }, [guests])

  const activeWarmZones = useMemo(() => {
    const activeZ = new Set(venue.warmZones.filter((z) => z.active).map((z) => z.zoneId))
    if (venue.heaters.length > 0) {
      const hActive = new Set(venue.heaters.filter((h) => h.active).map((h) => h.warmZoneId))
      return new Set([...activeZ].filter((z) => hActive.has(z)))
    }
    return activeZ
  }, [venue.warmZones, venue.heaters])

  const renderTable = (table: VenueTable) => {
    const seats = seatAllocations[table.tableId] || []
    const isSelected = selectedTableId === table.tableId
    const isHighlighted = highlightedTableIds.includes(table.tableId)
    const isConflict = conflictTableIds.includes(table.tableId)
    const isWarm = Boolean(table.warmZoneId && activeWarmZones.has(table.warmZoneId))
    const occCount = seats.filter((s) => s.guestId !== null).length
    const spareCount = Math.max(0, table.capacity - occCount)

    const seatOrbitRadius = table.radius + 11

    return (
      <Group
        key={table.tableId}
        x={table.positionX}
        y={table.positionY}
        draggable={editable}
        onClick={() => onSelectTable?.(table.tableId)}
        onTap={() => onSelectTable?.(table.tableId)}
        onDragEnd={(e) => {
          onMoveTable?.(table.tableId, Math.round(e.target.x()), Math.round(e.target.y()))
        }}
        onMouseEnter={() => {
          setHoveredInfo(
            `${table.tableId} • ${occCount}/${table.capacity} seated (${spareCount} reserve) • WC slots: ${table.accessiblePositions}${table.warmZoneId ? ` • Zone ${table.warmZoneId}` : ''}${table.nearDraught ? ' • Draught zone' : ''}`
          )
        }}
        onMouseLeave={() => setHoveredInfo(null)}
      >
        {/* Highlight / Selection Halo */}
        {(isSelected || isHighlighted || isConflict) && (
          <Circle
            radius={table.radius + 20}
            stroke={isConflict ? '#DC2626' : isSelected ? '#722F37' : '#C5A059'}
            strokeWidth={isSelected ? 3 : 2}
            dash={isHighlighted && !isSelected ? [6, 4] : undefined}
            fill={isSelected ? 'rgba(197, 160, 89, 0.12)' : undefined}
          />
        )}

        {/* Cold / Draught outer ring */}
        {table.nearDraught && (
          <Circle
            radius={table.radius + 16}
            stroke="#2563EB"
            strokeWidth={1.5}
            dash={[4, 4]}
          />
        )}

        {/* Table surface */}
        <Circle
          radius={table.radius - 4}
          fill={
            !table.available
              ? '#D1D5DB'
              : isWarm
                ? '#FFF7E6'
                : table.nearDraught
                  ? '#EFF6FF'
                  : '#FFFFFF'
          }
          stroke={
            !table.available
              ? '#6B7280'
              : isConflict
                ? '#DC2626'
                : isWarm
                  ? '#D97706'
                  : table.nearDraught
                    ? '#2563EB'
                    : '#C5A059'
          }
          strokeWidth={isSelected ? 2.5 : 1.5}
          shadowColor="rgba(32, 33, 36, 0.1)"
          shadowBlur={6}
          shadowOffsetY={2}
        />

        {/* Table ID & Occupancy */}
        <Text
          text={table.tableId}
          x={-22}
          y={-11}
          width={44}
          align="center"
          fontSize={11}
          fontStyle="bold"
          fill={!table.available ? '#4B5563' : '#202124'}
        />
        <Text
          text={!table.available ? 'OFF' : seats.length > 0 ? `${occCount}/${table.capacity}` : `${table.capacity}s`}
          x={-22}
          y={3}
          width={44}
          align="center"
          fontSize={9}
          fill="#6B7280"
        />

        {/* Individual seats around perimeter */}
        {Array.from({ length: table.capacity }).map((_, idx) => {
          const angle = (idx / table.capacity) * Math.PI * 2 - Math.PI / 2
          const sx = Math.cos(angle) * seatOrbitRadius
          const sy = Math.sin(angle) * seatOrbitRadius
          const seat = seats[idx]
          const isAccessible = seat ? seat.isAccessibleSeat : idx < table.accessiblePositions

          let fill = '#E5DEC9'
          let stroke = '#B0A48A'
          if (!table.available) {
            fill = SEAT_COLORS.UNAVAILABLE
            stroke = '#6B7280'
          } else if (seat) {
            if (seat.guestId) {
              const g = guestMap.get(seat.guestId)
              if (g?.accessibilityRequired || isAccessible) {
                fill = seat.locked ? '#14532D' : '#15803D'
              } else {
                fill = seat.locked ? SEAT_COLORS.LOCKED : SEAT_COLORS.ASSIGNED
              }
              stroke = seat.locked ? '#C5A059' : '#4A1D22'
            } else if (isAccessible) {
              fill = '#BBF7D0'
              stroke = '#15803D'
            } else {
              fill = SEAT_COLORS.RESERVED
              stroke = '#A4823E'
            }
          } else if (isAccessible) {
            fill = '#BBF7D0'
            stroke = '#15803D'
          }

          return (
            <Group key={`${table.tableId}-s-${idx}`} x={sx} y={sy}>
              <Circle
                radius={5.5}
                fill={fill}
                stroke={isConflict ? '#DC2626' : stroke}
                strokeWidth={seat?.locked || isConflict ? 1.8 : 1}
              />
              {seat?.locked && (
                <Circle radius={2} fill="#FAF6ED" />
              )}
            </Group>
          )
        })}
      </Group>
    )
  }

  return (
    <div className="flex flex-col gap-2">
      {/* Toolbar & Legend */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-gold/25 bg-ivory px-3 py-2 text-xs">
        <div className="flex flex-wrap items-center gap-3">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-3 w-3 rounded-full bg-burgundy inline-block" /> Assigned
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-3 w-3 rounded-full bg-gold inline-block" /> Strategic Reserve
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-3 w-3 rounded-full bg-emerald-brand inline-block" /> Wheelchair Slot
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-3 w-3 rounded-full border-2 border-blue-600 bg-blue-50 inline-block" /> Cold / Draught
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-3 w-3 rounded-full bg-amber-100 border border-amber-600 inline-block" /> Warm Zone
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-3 w-3 rounded-full bg-gray-400 inline-block" /> Unavailable
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-3 w-3 rounded-full bg-burgundy-dark border-2 border-gold inline-block" /> Locked
          </span>
        </div>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setScale((s) => Math.max(0.45, +(s - 0.1).toFixed(2)))}
            className="rounded border border-gold/40 bg-white px-2 py-0.5 font-medium hover:bg-ivory-dark"
          >
            −
          </button>
          <span className="w-11 text-center font-mono text-[11px]">{Math.round(scale * 100)}%</span>
          <button
            type="button"
            onClick={() => setScale((s) => Math.min(1.4, +(s + 0.1).toFixed(2)))}
            className="rounded border border-gold/40 bg-white px-2 py-0.5 font-medium hover:bg-ivory-dark"
          >
            +
          </button>
          <button
            type="button"
            onClick={() => setScale(0.76)}
            className="rounded border border-gold/40 bg-white px-2 py-0.5 hover:bg-ivory-dark"
          >
            Reset
          </button>
        </div>
      </div>

      {/* Konva Canvas Container */}
      <div className="relative overflow-auto rounded-xl border border-gold/30 bg-[#FBF8F1]" style={{ height }}>
        <Stage
          width={Math.round(venue.width * scale)}
          height={Math.round(venue.height * scale)}
          scaleX={scale}
          scaleY={scale}
        >
          <Layer>
            {/* Venue Floor */}
            <Rect
              x={12}
              y={12}
              width={venue.width - 24}
              height={venue.height - 24}
              cornerRadius={16}
              fill="#FAF6ED"
              stroke="#C5A059"
              strokeWidth={1.5}
            />

            {/* Accessible Walkways */}
            {venue.walkways.map((w) => (
              <Group key={w.walkwayId}>
                <Line
                  points={w.points}
                  stroke="#E5DEC9"
                  strokeWidth={w.width}
                  lineCap="round"
                />
                <Line
                  points={w.points}
                  stroke="#15803D"
                  strokeWidth={1.5}
                  dash={[8, 6]}
                  opacity={0.45}
                />
              </Group>
            ))}

            {/* Warm Zones */}
            {venue.warmZones.map((z) => (
              <Group key={z.zoneId} x={z.x} y={z.y}>
                <Rect
                  width={z.width}
                  height={z.height}
                  cornerRadius={14}
                  fill={z.active ? 'rgba(217, 119, 6, 0.08)' : 'rgba(156, 163, 175, 0.1)'}
                  stroke={z.active ? '#D97706' : '#9CA3AF'}
                  strokeWidth={1.5}
                  dash={z.active ? [8, 4] : [4, 4]}
                />
                <Text
                  text={`${z.name} ${z.active ? '(ACTIVE)' : '(OFFLINE)'}`}
                  x={10}
                  y={8}
                  fontSize={11}
                  fontStyle="bold"
                  fill={z.active ? '#B45309' : '#6B7280'}
                />
              </Group>
            ))}

            {/* Heaters */}
            {venue.heaters.map((h) => (
              <Group key={h.heaterId} x={h.positionX} y={h.positionY}>
                <Circle
                  radius={12}
                  fill={h.active ? '#F59E0B' : '#9CA3AF'}
                  stroke="#78350F"
                  strokeWidth={1.5}
                />
                <Text
                  text={h.active ? '🔥' : '✕'}
                  x={-7}
                  y={-7}
                  fontSize={12}
                />
              </Group>
            ))}

            {/* Entrances (Potential Draught) */}
            {venue.entrances.map((e) => (
              <Group key={e.entranceId} x={e.positionX} y={e.positionY}>
                <Rect
                  width={e.width}
                  height={e.height}
                  cornerRadius={4}
                  fill="#DBEAFE"
                  stroke="#2563EB"
                  strokeWidth={1.5}
                />
                <Text
                  text={e.label}
                  x={-10}
                  y={e.height + 6}
                  fontSize={10}
                  fill="#1D4ED8"
                />
              </Group>
            ))}

            {/* Mandap / Main Stage */}
            <Group x={venue.stage.positionX} y={venue.stage.positionY}>
              <Rect
                width={venue.stage.width}
                height={venue.stage.height}
                cornerRadius={12}
                fill="#722F37"
                stroke="#C5A059"
                strokeWidth={2.5}
              />
              <Text
                text={venue.stage.label}
                x={0}
                y={venue.stage.height / 2 - 8}
                width={venue.stage.width}
                align="center"
                fontSize={15}
                fontStyle="bold"
                fill="#FAF6ED"
              />
            </Group>

            {/* Tables */}
            {venue.tables.map(renderTable)}
          </Layer>
        </Stage>

        {hoveredInfo && (
          <div className="pointer-events-none sticky bottom-2 left-2 ml-2 inline-block rounded-md bg-charcoal/90 px-3 py-1.5 text-xs text-ivory shadow">
            {hoveredInfo}
          </div>
        )}
      </div>
    </div>
  )
}
