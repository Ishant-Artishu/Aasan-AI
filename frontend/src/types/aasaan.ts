export type RsvpStatus = 'CONFIRMED' | 'PENDING' | 'CANCELLED'
export type WarmthPreference = 'HIGH' | 'MEDIUM' | 'LOW' | 'NONE'
export type SolverStatus = 'OPTIMAL' | 'FEASIBLE' | 'INFEASIBLE' | 'MODEL_INVALID' | 'UNKNOWN'
export type VerificationStatus = 'VERIFIED' | 'FAILED' | 'UNVERIFIED'
export type SeatStatus = 'ASSIGNED' | 'RESERVED' | 'WHEELCHAIR_RESERVED' | 'AVAILABLE' | 'UNAVAILABLE' | 'LOCKED'
export type ScenarioType =
  | 'UNEXPECTED_FAMILY'
  | 'ADDITIONAL_WHEELCHAIR'
  | 'HEATER_FAILURE'
  | 'TABLE_UNAVAILABLE'
  | 'FAMILY_CANCELLATION'
  | 'NEW_SEPARATION'
  | 'COMBINED'

export interface Guest {
  guestId: string
  name: string
  familyId: string
  rsvpStatus: RsvpStatus
  accessibilityRequired: boolean
  warmthPreference: WarmthPreference
  mandatoryThermal: boolean
  isVip: boolean
  isElder: boolean
  caregiverId: string | null
  mustSitWith: string[]
  mustNotSitWith: string[]
  preferredCompanions: string[]
  preferredTableId: string | null
  assignedTableId: string | null
  assignedSeatIndex: number | null
  checkedIn: boolean
  locked: boolean
  notes?: string | null
}

export interface WarmZone {
  zoneId: string
  name: string
  heaterIds: string[]
  active: boolean
  x: number
  y: number
  width: number
  height: number
}

export interface Heater {
  heaterId: string
  label: string
  warmZoneId: string
  positionX: number
  positionY: number
  radius: number
  active: boolean
}

export interface Entrance {
  entranceId: string
  label: string
  positionX: number
  positionY: number
  width: number
  height: number
  draughtRadius: number
}

export interface Stage {
  label: string
  positionX: number
  positionY: number
  width: number
  height: number
}

export interface Walkway {
  walkwayId: string
  label: string
  points: number[]
  width: number
}

export interface VenueTable {
  tableId: string
  label?: string
  capacity: number
  accessiblePositions: number
  warmZoneId: string | null
  nearDraught: boolean
  stageDistance: number
  positionX: number
  positionY: number
  radius: number
  available: boolean
  accessibleSeatIndices: number[]
}

export interface VenueConfig {
  venueId: string
  name: string
  width: number
  height: number
  stage: Stage
  tables: VenueTable[]
  warmZones: WarmZone[]
  heaters: Heater[]
  entrances: Entrance[]
  walkways: Walkway[]
}

export interface Constraint {
  constraintId: string
  type: 'SEPARATION' | 'GROUPING' | 'CAREGIVER' | 'ACCESSIBILITY' | 'THERMAL' | 'LOCKED' | 'PREFERENCE'
  guestIds: string[]
  tableId?: string | null
  warmZoneRequired?: boolean | null
  hard: boolean
  weight: number
  description: string
  source?: string
}

export interface SeatAllocation {
  tableId: string
  seatIndex: number
  guestId: string | null
  guestName: string | null
  familyId: string | null
  isAccessibleSeat: boolean
  isWarmZone: boolean
  isDraughtZone: boolean
  status: SeatStatus
  locked: boolean
}

export interface ValidationCheck {
  rule: string
  passed: boolean
  details: string
}

export interface ValidationReport {
  passed: boolean
  checks: ValidationCheck[]
  violationCount: number
  errors: string[]
}

export interface SeatingPlan {
  planId: string
  eventId: string
  version: number
  inputVersion: number
  algorithm: string
  strategyName: string
  solverStatus: SolverStatus
  preferenceCost: number
  resilienceScore: number | null
  worstCaseRelocation: number | null
  meanRelocation: number | null
  verifiedCount: number
  failedCount: number
  unverifiedCount: number
  totalScenarios: number
  assignments: Record<string, string>
  seatAllocations: Record<string, SeatAllocation[]>
  tableReserve: Record<string, number>
  validationStatus: 'PASSED' | 'FAILED' | 'PENDING'
  validationReport: ValidationReport | null
  infeasibilityReasons: string[]
  runtimeMs: number
  published: boolean
  createdAt: string
}

export interface ResilienceContract {
  contractId: string
  eventId: string
  maxUnexpectedFamilySize: number
  additionalWheelchairPositions: number
  heatedZoneFailuresTolerated: number
  tableFailuresTolerated: number
  maxExistingGuestRelocation: number
  lockedGuestsMovedAllowed: number
  mandatoryViolationsAllowed: number
  combinedDisruptionsEnabled: boolean
  updatedAt: string
}

export interface RelocationDetail {
  guestId: string
  guestName: string
  familyId: string
  fromTableId: string
  toTableId: string
}

export interface ScenarioResult {
  scenarioId: string
  scenarioName: string
  scenarioType: ScenarioType
  candidateId: string
  solverStatus: string
  verificationStatus: VerificationStatus
  movedGuests: number | null
  newGuestsAccommodated: number
  lockedGuestsMoved: number
  hardConstraintViolations: number
  executionTimeMs: number
  withinBudget: boolean
  relocations: RelocationDetail[]
  newAssignments: Record<string, string>
  failureReason?: string | null
  overflowSuggestion?: string | null
}

export interface ComparisonMetrics {
  planId: string
  strategyName: string
  initialPreferenceCost: number
  planningLatencyMs: number
  reserveCapacityTotal: number
  reserveUtilizationPct: number
  totalScenarios: number
  verifiedScenarios: number
  failedScenarios: number
  unverifiedScenarios: number
  recoverySuccessRate: number
  meanGuestRelocation: number
  worstCaseRelocation: number
  mandatoryViolations: number
  meanRecoveryLatencyMs: number
}

export interface ComparisonResult {
  eventId: string
  conventional: ComparisonMetrics
  aasan: ComparisonMetrics
  conventionalResults: ScenarioResult[]
  aasanResults: ScenarioResult[]
  hypothesisSupported: boolean
  summary: string
}

export interface ResilienceCertificate {
  certificateId: string
  eventId: string
  eventName: string
  planId: string
  planVersion: number
  inputVersion: number
  currentInputVersion: number
  confirmedGuests: number
  availableCapacity: number
  strategicReserveCapacity: number
  contractId: string
  contractSummary: Record<string, unknown>
  solverSettings: Record<string, unknown>
  totalScenarios: number
  verifiedScenarios: number
  failedScenarios: number
  unverifiedScenarios: number
  resilienceScore: number
  worstCaseRelocation: number
  meanRelocation: number
  mandatoryViolations: number
  lockedAssignmentsModified: number
  status: 'FULLY SATISFIED' | 'PARTIALLY SATISFIED' | 'FAILED' | 'OUTDATED'
  outdated: boolean
  scenarioResults: ScenarioResult[]
  createdAt: string
}

export interface EventMeta {
  eventId: string
  ownerId: string
  eventName: string
  eventDate: string
  activePlanId: string | null
  conventionalPlanId: string | null
  version: number
  inputVersion: number
  isDemo: boolean
  createdAt: string
}

export interface EventDashboardData {
  event: EventMeta
  venue: VenueConfig
  guestSummary: {
    total: number
    confirmed: number
    checkedIn: number
    locked: number
    wheelchair: number
    warmthHigh: number
  }
  constraintsCount: number
  contract: ResilienceContract
  plans: Omit<SeatingPlan, 'seatAllocations'>[]
  activePlan: SeatingPlan | null
  latestCertificate: ResilienceCertificate | null
  comparison: ComparisonResult | null
}

export interface JobStatus {
  jobId: string
  eventId: string
  jobType: string
  state: 'PENDING' | 'RUNNING' | 'COMPLETED' | 'FAILED'
  stage: string
  progress: number
  totalSteps: number
  completedSteps: number
  resultId?: string | null
  error?: string | null
  details: Record<string, unknown>
}

export interface AiActionProposal {
  proposalId: string
  action: 'UPDATE_PREFERENCE' | 'ADD_CONSTRAINT' | 'ADD_GUESTS' | 'SIMULATE_DISRUPTION' | 'REQUEST_CLARIFICATION'
  summary: string
  confidence: number
  matchedGuestIds: string[]
  ambiguousCandidates: { guestId: string; name: string; familyId: string }[]
  payload: Record<string, unknown>
  requiresConfirmation: boolean
}

export interface AiInterpretResponse {
  originalInstruction: string
  detectedLanguage: string
  proposals: AiActionProposal[]
  guardrailNotes: string[]
  validationWarnings: string[]
  requiresOrganizerApproval: boolean
}
