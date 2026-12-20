import { api } from './api'
import type { EventDashboardData, JobStatus } from '../types/aasaan'

async function waitForJob(job: JobStatus) {
  const until = Date.now() + 15 * 60_000
  while (job.state !== 'COMPLETED') {
    if (job.state === 'FAILED') throw new Error(job.error || 'The solver could not validate this plan.')
    if (Date.now() > until) throw new Error('This job is still running. Check its status before retrying.')
    await new Promise(resolve => setTimeout(resolve, 2000))
    job = await api.getJob(job.jobId)
  }
  return job
}

export async function buildComparison(start: EventDashboardData, report: (s: string) => void) {
  const active = start.activePlan
  const id = start.event.eventId
  const checkCurrent = (data: EventDashboardData) => {
    if (!active || data.activePlan?.planId !== active.planId ||
        data.event.inputVersion !== active.inputVersion ||
        data.activePlan.validationStatus !== 'PASSED' ||
        JSON.stringify(data.contract) !== JSON.stringify(start.contract)) {
      throw new Error('The plan or contract changed. Refresh before comparing.')
    }
  }
  checkCurrent(start)
  if (!active) throw new Error('Generate a seating plan first.')
  report('1 of 2 · Solving the comfort-first baseline…')
  const baseline = await waitForJob(await api.generatePlan(id, 'CONVENTIONAL', 20))
  const current = await api.getEventDashboard(id)
  checkCurrent(current)
  const plan = current.plans.find(p => p.planId === baseline.resultId)
  if (!plan || plan.planId === active.planId || current.event.conventionalPlanId !== plan.planId ||
      plan.inputVersion !== active.inputVersion || plan.validationStatus !== 'PASSED' ||
      !['FEASIBLE','OPTIMAL'].includes(plan.solverStatus)) {
    throw new Error('No validated baseline is available for these guests. Your active plan is unchanged.')
  }
  report('2 of 2 · Testing both plans against the same disruptions…')
  await waitForJob(await api.runSimulations(id, active.planId, true))
  const result = await api.getEventDashboard(id)
  checkCurrent(result)
  if (result.comparison?.aasan.planId !== active.planId ||
      result.comparison.conventional.planId !== plan.planId) {
    throw new Error('No matching comparison was returned. Refresh to check the latest results.')
  }
  return result
}
