import { afterEach, expect, it, vi } from 'vitest'
import { render, fireEvent, screen, waitFor, cleanup } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { buildComparison } from '../services/comparison'
import { api } from '../services/api'
import { ResilienceLab } from '../pages/ResilienceLab'
import type { EventDashboardData, JobStatus } from '../types/aasaan'

vi.mock('../services/api', () => ({ api: {
  generatePlan: vi.fn(), getJob: vi.fn(), getEventDashboard: vi.fn(),
  runSimulations: vi.fn(), getPlan: vi.fn()
} }))
const plan = {planId:'D', strategyName:'Heated zone', inputVersion:1,
  solverStatus:'FEASIBLE', validationStatus:'PASSED', resilienceScore:100}
const base = {...plan, planId:'A2', strategyName:'Comfort first'}
const start = {event:{eventId:'ev',inputVersion:1}, activePlan:plan,
  plans:[plan, {...base, planId:'A1', solverStatus:'UNKNOWN',resilienceScore:null}],
  contract:{maxExistingGuestRelocation:12}} as unknown as EventDashboardData
const ready = {...start, event:{...start.event, conventionalPlanId:'A2'},
  plans:[base, ...start.plans]} as EventDashboardData
const done = {...ready, comparison:{aasan:{planId:'D'},conventional:{planId:'A2'},
  aasanResults:[],conventionalResults:[],summary:'Both plans evaluated.'}} as unknown as EventDashboardData
const job = {state:'COMPLETED',jobId:'test',resultId:'A2'} as JobStatus
afterEach(() => { cleanup(); vi.resetAllMocks(); vi.useRealTimers() })

it('builds a new baseline, waits and compares only the active plan',async () => {
  vi.useFakeTimers()
  vi.mocked(api.generatePlan).mockResolvedValue({...job,state:'PENDING'})
  vi.mocked(api.getJob).mockResolvedValue(job)
  vi.mocked(api.getEventDashboard).mockResolvedValueOnce(ready).mockResolvedValueOnce(done)
  vi.mocked(api.runSimulations).mockResolvedValue(job)
  const run = buildComparison(start, vi.fn())
  await vi.advanceTimersByTimeAsync(2000)
  expect(await run).toEqual(done)
  expect(api.generatePlan).toHaveBeenCalledWith('ev','CONVENTIONAL',20)
  expect(api.runSimulations).toHaveBeenCalledWith('ev','D',true)
})
it('rejects stale input without starting a second job',async () => {
  vi.mocked(api.generatePlan).mockResolvedValue(job)
  vi.mocked(api.getEventDashboard).mockResolvedValue({...ready,event:{...ready.event,inputVersion:2}})
  await expect(buildComparison(start,vi.fn())).rejects.toThrow('changed')
  expect(api.runSimulations).not.toHaveBeenCalled()
})
it('does not treat an unknown baseline as a measured result',async () => {
  vi.mocked(api.generatePlan).mockResolvedValue(job)
  vi.mocked(api.getEventDashboard).mockResolvedValue(start)
  await expect(buildComparison(start,vi.fn())).rejects.toThrow('No validated baseline')
  expect(api.runSimulations).not.toHaveBeenCalled()
})
it('offers recovery when the simulator is empty and presents a solver failure', async () => {
  vi.mocked(api.getEventDashboard).mockResolvedValue(start)
  vi.mocked(api.generatePlan).mockResolvedValue({...job,state:'FAILED',error:'Baseline timed out'})
  vi.mocked(api.getPlan).mockResolvedValue({plan:start.activePlan!,simulationResults:[]})
  const qc = new QueryClient({defaultOptions:{queries:{retry:false}}})
  render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={['/events/ev/resilience']}>
    <Routes><Route path="/events/:eventId/resilience" element={<ResilienceLab />} /></Routes>
  </MemoryRouter></QueryClientProvider>)
  const button = await screen.findByRole('button',{name:'Build comparison'})
  await waitFor(()=>expect(button).toBeEnabled())
  fireEvent.click(button)
  expect(await screen.findByRole('alert')).toHaveTextContent('Baseline timed out')
  expect(api.runSimulations).not.toHaveBeenCalled()
})
