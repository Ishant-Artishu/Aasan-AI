import type { ScenarioResult, ComparisonResult } from '../types/aasaan'

// Only verified solutions and independently valid solutions over budget can be re-scored.
export function eligibleMoves(row: ScenarioResult) {
  const m = row.movedGuests
  if (m == null || !Number.isInteger(m) || m < 0 || row.hardConstraintViolations !== 0 ||
    row.lockedGuestsMoved !== 0 || !['FEASIBLE', 'OPTIMAL'].includes(row.solverStatus)) return null
  if (row.verificationStatus === 'VERIFIED') return m
  if (row.verificationStatus === 'FAILED' && !row.withinBudget &&
    row.failureReason?.startsWith('Required ' + m + ' guest relocations, exceeding contract budget K=')) return m
  return null
}

export function countAt(rows: ScenarioResult[], k: number) {
  return rows.filter(row => (eligibleMoves(row) ?? Infinity) <= k).length
}

export function pairedMoves(comp: ComparisonResult) {
  let count = 0, before = 0, after = 0
  for (const r of comp.aasanResults) {
    const c = comp.conventionalResults.find(x => x.scenarioId === r.scenarioId)
    if (!c || c.verificationStatus !== 'VERIFIED' || r.verificationStatus !== 'VERIFIED' ||
        c.movedGuests == null || r.movedGuests == null) continue
    count++
    before += c.movedGuests
    after += r.movedGuests
  }
  return { count, before, after }
}

// Excludes names, assignments, relocation records, free text and authentication data.
export function publicSnapshot(comp: ComparisonResult, k: number, size: number) {
  const take = (r: ScenarioResult) => ({
    type:r.scenarioType, status:r.verificationStatus, solver:r.solverStatus,
    moves:r.movedGuests, eligible:eligibleMoves(r) !== null, milliseconds:r.executionTimeMs
  })
  const metrics = ({ verifiedScenarios, failedScenarios, unverifiedScenarios, totalScenarios,
    planningLatencyMs, initialPreferenceCost }: ComparisonResult['aasan']) => ({
    verifiedScenarios, failedScenarios, unverifiedScenarios, totalScenarios, planningLatencyMs, initialPreferenceCost
  })
  return {
    schema:'aasan-comparison-1', exportedAt:new Date().toISOString(), guests:size,
    k, conventional:metrics(comp.conventional), rapid:metrics(comp.aasan),
    sharedVerified:pairedMoves(comp), scenarios:comp.aasanResults.map((r,i) => {
      const c = comp.conventionalResults.find(x=>x.scenarioId === r.scenarioId)
      return {number:i+1,rapid:take(r),conventional:c ? take(c) : null}
    })
  }
}
