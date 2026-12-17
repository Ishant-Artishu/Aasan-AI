import type {
  AiInterpretResponse,
  ComparisonResult,
  Constraint,
  EventDashboardData,
  EventMeta,
  Guest,
  JobStatus,
  ResilienceCertificate,
  ResilienceContract,
  SeatingPlan,
  ScenarioResult,
  VenueConfig,
} from '../types/aasaan'

const BASE_URL = import.meta.env.VITE_API_URL || '/api'

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  })
  if (!res.ok) {
    let detail = `HTTP ${res.status}`
    try {
      const data = await res.json()
      detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail || data)
    } catch {
      // ignore json parse error
    }
    throw new Error(detail)
  }
  return res.json() as Promise<T>
}

export const api = {
  listEvents: () => apiFetch<EventMeta[]>('/events'),
  createEvent: (eventName: string, eventDate: string) =>
    apiFetch<EventMeta>('/events', {
      method: 'POST',
      body: JSON.stringify({ eventName, eventDate }),
    }),
  createDemoEvent: () => apiFetch<EventMeta>('/events/demo', { method: 'POST' }),
  getEventDashboard: (eventId: string) => apiFetch<EventDashboardData>(`/events/${eventId}`),

  getGuests: (eventId: string) => apiFetch<Guest[]>(`/events/${eventId}/guests`),
  importGuestsCsv: (eventId: string, csvText: string, replace = true) =>
    apiFetch<{ importedCount: number; totalGuests: number; warnings: string[] }>(
      `/events/${eventId}/guests/import`,
      { method: 'POST', body: JSON.stringify({ csvText, replace }) }
    ),
  addGuests: (eventId: string, guests: Partial<Guest>[]) =>
    apiFetch<{ event: EventMeta; added: Guest[] }>(`/events/${eventId}/guests`, {
      method: 'POST',
      body: JSON.stringify(guests),
    }),
  updateGuest: (eventId: string, guestId: string, patch: Partial<Guest>) =>
    apiFetch<{ event: EventMeta; guest: Guest }>(`/events/${eventId}/guests/${guestId}`, {
      method: 'PATCH',
      body: JSON.stringify(patch),
    }),
  checkInGuest: (eventId: string, guestId: string, lockSeat = true) =>
    apiFetch<{ event: EventMeta; guest: Guest }>(`/events/${eventId}/guests/${guestId}/check-in`, {
      method: 'POST',
      body: JSON.stringify({ lockSeat }),
    }),

  updateVenue: (eventId: string, venue: VenueConfig) =>
    apiFetch<{ event: EventMeta; venue: VenueConfig }>(`/events/${eventId}/venue`, {
      method: 'PUT',
      body: JSON.stringify(venue),
    }),

  getConstraints: (eventId: string) => apiFetch<Constraint[]>(`/events/${eventId}/constraints`),
  addConstraint: (eventId: string, constraint: Constraint) =>
    apiFetch<{ event: EventMeta; constraint: Constraint }>(`/events/${eventId}/constraints`, {
      method: 'POST',
      body: JSON.stringify(constraint),
    }),
  deleteConstraint: (eventId: string, constraintId: string) =>
    apiFetch<EventMeta>(`/events/${eventId}/constraints/${constraintId}`, { method: 'DELETE' }),

  generatePlan: (eventId: string, mode = 'RAPID') =>
    apiFetch<JobStatus>(`/events/${eventId}/plans/generate`, {
      method: 'POST',
      body: JSON.stringify({ mode }),
    }),
  getPlan: (eventId: string, planId: string) =>
    apiFetch<{ plan: SeatingPlan; simulationResults: ScenarioResult[] }>(
      `/events/${eventId}/plans/${planId}`
    ),
  publishPlan: (eventId: string, planId: string, expectedVersion: number) =>
    apiFetch<{ event: EventMeta; plan: SeatingPlan }>(`/events/${eventId}/plans/${planId}/publish`, {
      method: 'POST',
      body: JSON.stringify({ expectedVersion }),
    }),

  saveContract: (eventId: string, contract: Partial<ResilienceContract>) =>
    apiFetch<ResilienceContract>(`/events/${eventId}/contracts`, {
      method: 'POST',
      body: JSON.stringify(contract),
    }),
  runSimulations: (eventId: string, planId?: string, compareConventional = true) =>
    apiFetch<JobStatus>(`/events/${eventId}/simulations`, {
      method: 'POST',
      body: JSON.stringify({ planId, compareConventional }),
    }),
  getComparison: (eventId: string) => apiFetch<ComparisonResult>(`/events/${eventId}/comparison`),
  getJob: (jobId: string) => apiFetch<JobStatus>(`/jobs/${jobId}`),
  listCertificates: (eventId: string) => apiFetch<ResilienceCertificate[]>(`/events/${eventId}/certificates`),

  previewRecovery: (eventId: string, scenario: Record<string, unknown>) =>
    apiFetch<{
      eventVersion: number
      basePlanId: string
      solverStatus: string
      movedGuests: number | null
      newGuestsAccommodated: number
      lockedGuestsMoved: number
      relocations: { guestId: string; guestName: string; familyId: string; fromTableId: string; toTableId: string }[]
      newAssignments: Record<string, string>
      executionTimeMs: number
      validationPassed: boolean
      validationErrors: string[]
      failureReason?: string | null
      overflowSuggestion?: string | null
    }>(`/events/${eventId}/recovery/preview`, {
      method: 'POST',
      body: JSON.stringify(scenario),
    }),
  commitRecovery: (eventId: string, scenario: Record<string, unknown>, expectedVersion: number) =>
    apiFetch<{ event: EventMeta; plan: SeatingPlan; movedGuests: number }>(
      `/events/${eventId}/recovery/commit`,
      { method: 'POST', body: JSON.stringify({ scenario, expectedVersion }) }
    ),

  interpretAi: (eventId: string, instruction: string) =>
    apiFetch<AiInterpretResponse>(`/events/${eventId}/ai/interpret`, {
      method: 'POST',
      body: JSON.stringify({ instruction }),
    }),
}
