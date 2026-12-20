import React, { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { AlertCircle, CheckCircle2, FlaskConical, Play, Scale, ShieldAlert } from 'lucide-react'
import { BudgetAdvisor } from '../components/BudgetAdvisor'
import { buildComparison } from '../services/comparison'
import { api } from '../services/api'
import { useUiStore } from '../stores/useEventStore'
import type { ResilienceContract, ScenarioResult } from '../types/aasaan'
import { Badge, Card } from '../components/ui/Card'

export const ResilienceLab: React.FC = () => {
  const { eventId = '' } = useParams()
  const queryClient = useQueryClient()
  const { activeJobId, setActiveJobId } = useUiStore()
  const [filterStatus, setFilterStatus] = useState<'ALL' | 'VERIFIED' | 'FAILED' | 'UNVERIFIED'>('ALL')
  const [selectedScenario, setSelectedScenario] = useState<ScenarioResult | null>(null)
  const [contractDraft, setContractDraft] = useState<Partial<ResilienceContract>>({})

  const { data: dash } = useQuery({
    queryKey: ['event', eventId],
    queryFn: () => api.getEventDashboard(eventId),
    enabled: Boolean(eventId),
  })

  const { data: planDetail } = useQuery({
    queryKey: ['plan-detail', eventId, dash?.activePlan?.planId],
    queryFn: () => api.getPlan(eventId, dash!.activePlan!.planId),
    enabled: Boolean(dash?.activePlan?.planId),
  })

  useEffect(() => {
    if (dash?.contract) {
      setContractDraft(dash.contract)
    }
  }, [dash?.contract])

  const saveAndRunMut = useMutation({
    mutationFn: async () => {
      await api.saveContract(eventId, contractDraft)
      if (!dash?.activePlan?.planId) {
        return api.generatePlan(eventId, 'RAPID')
      }
      return api.runSimulations(eventId, dash.activePlan.planId, true)
    },
    onSuccess: (job) => {
      setActiveJobId(job.jobId)
      queryClient.invalidateQueries({ queryKey: ['event', eventId] })
    },
  })

  const generateRapidMut = useMutation({
    mutationFn: async () => {
      await api.saveContract(eventId, contractDraft)
      return api.generatePlan(eventId, 'RAPID')
    },
    onSuccess: (job) => setActiveJobId(job.jobId),
  })

  const [step, setStep] = useState('')
  const compare = useMutation({
    mutationFn: () => {
      if (!dash) throw new Error('Load the event before comparing.')
      return buildComparison(dash, setStep)
    },
    retry: false,
    onSuccess: result => {
      queryClient.setQueryData(['event', result.event.eventId], result)
      setSelectedScenario(null)
      queryClient.invalidateQueries({ queryKey: ['plan-detail', result.event.eventId] })
      queryClient.invalidateQueries({ queryKey: ['certificates', result.event.eventId] })
    },
    onError: () => queryClient.invalidateQueries({ queryKey: ['event', eventId] }),
  })
  const busy = !!activeJobId || generateRapidMut.isPending || saveAndRunMut.isPending || compare.isPending
  const changed = !!dash && JSON.stringify(dash.contract) !== JSON.stringify(contractDraft)
  const candidates = (dash?.plans ?? []).filter(p => p.inputVersion === dash?.event.inputVersion)
  const latest = candidates.filter((p, i) =>
    candidates.findIndex(v => v.strategyName === p.strategyName) === i)
  const scenarioResults = planDetail?.simulationResults || []
  const filteredResults = scenarioResults.filter((r) =>
    filterStatus === 'ALL' ? true : r.verificationStatus === filterStatus
  )
  const comp = dash?.comparison && dash.comparison.aasan.planId === dash.activePlan?.planId &&
    dash.comparison.conventional.planId === dash.event.conventionalPlanId ? dash.comparison : null
  const incomplete = comp && (comp.aasan.unverifiedScenarios || comp.conventional.unverifiedScenarios)
  const identical = comp && comp.aasan.planId === comp.conventional.planId

  const chartData =
    comp?.aasanResults.map((ar) => {
      const cr = comp.conventionalResults.find((c) => c.scenarioId === ar.scenarioId)
      return {
        name: ar.scenarioId,
        AASAN: ar.movedGuests,
        Conventional: cr?.movedGuests ?? null,
      }
    }) || []

  return (
    <div className="space-y-6">
      {/* Top Banner */}
      <Card className="flex flex-wrap items-center justify-between gap-4 p-5">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-burgundy/10 p-2.5 text-burgundy">
            <FlaskConical className="h-6 w-6" />
          </div>
          <div>
            <h2 className="font-serif text-xl font-bold text-burgundy">Resilience Laboratory</h2>
            <p className="text-xs text-charcoal/70">
              Define your Seating Resilience Contract, stress-test against explicit disruptions, and compare Conventional vs AASAN RAPID.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => generateRapidMut.mutate()}
            disabled={busy}
            className="inline-flex items-center gap-1.5 rounded-lg border border-burgundy/40 bg-white px-4 py-2 text-xs font-semibold text-burgundy hover:bg-ivory-dark"
          >
            Re-run Full RAPID Candidates
          </button>
          <button
            type="button"
            onClick={() => saveAndRunMut.mutate()}
            disabled={busy}
            className="inline-flex items-center gap-1.5 rounded-lg bg-burgundy px-4 py-2 text-xs font-semibold text-ivory hover:bg-burgundy-dark"
          >
            <Play className="h-3.5 w-3.5" />
            {saveAndRunMut.isPending ? 'Starting...' : 'Run Resilience Tests'}
          </button>
        </div>
      </Card>

      {/* Contract + Results Grid (Section 5.5) */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Contract Parameters */}
        <Card className="space-y-4 p-5 lg:col-span-4">
          <h3 className="font-serif text-base font-semibold text-burgundy">Seating Resilience Contract</h3>
          <fieldset disabled={busy} className="space-y-3 text-xs">
            <label className="flex items-center justify-between">
              <span>Max Unexpected Family Size</span>
              <input
                type="number"
                min={1}
                max={15}
                value={contractDraft.maxUnexpectedFamilySize ?? 6}
                onChange={(e) =>
                  setContractDraft((p) => ({ ...p, maxUnexpectedFamilySize: Number(e.target.value) }))
                }
                className="w-20 rounded border border-gold/40 px-2 py-1 text-right"
              />
            </label>
            <label className="flex items-center justify-between">
              <span>Additional Wheelchair Positions</span>
              <input
                type="number"
                min={0}
                max={10}
                value={contractDraft.additionalWheelchairPositions ?? 2}
                onChange={(e) =>
                  setContractDraft((p) => ({ ...p, additionalWheelchairPositions: Number(e.target.value) }))
                }
                className="w-20 rounded border border-gold/40 px-2 py-1 text-right"
              />
            </label>
            <label className="flex items-center justify-between">
              <span>Individual heater outages to test</span>
              <input
                type="number"
                min={0}
                max={3}
                value={contractDraft.heatedZoneFailuresTolerated ?? 1}
                onChange={(e) =>
                  setContractDraft((p) => ({ ...p, heatedZoneFailuresTolerated: Number(e.target.value) }))
                }
                className="w-20 rounded border border-gold/40 px-2 py-1 text-right"
              />
            </label>
            <label className="flex items-center justify-between">
              <span>Individual table closures to test</span>
              <input
                type="number"
                min={0}
                max={5}
                value={contractDraft.tableFailuresTolerated ?? 1}
                onChange={(e) =>
                  setContractDraft((p) => ({ ...p, tableFailuresTolerated: Number(e.target.value) }))
                }
                className="w-20 rounded border border-gold/40 px-2 py-1 text-right"
              />
            </label>
            <label className="flex items-center justify-between">
              <span>Max Existing Guest Relocation (K)</span>
              <input
                type="number"
                min={0}
                max={50}
                value={contractDraft.maxExistingGuestRelocation ?? 5}
                onChange={(e) =>
                  setContractDraft((p) => ({ ...p, maxExistingGuestRelocation: Number(e.target.value) }))
                }
                className="w-20 rounded border border-gold/40 px-2 py-1 text-right"
              />
            </label>
            <label className="flex items-center justify-between pt-1">
              <span>Combined Disruptions Enabled</span>
              <input
                type="checkbox"
                checked={contractDraft.combinedDisruptionsEnabled ?? true}
                onChange={(e) =>
                  setContractDraft((p) => ({ ...p, combinedDisruptionsEnabled: e.target.checked }))
                }
                className="h-4 w-4 accent-burgundy"
              />
            </label>
          </fieldset>

          {/* Candidate Strategies Evaluated */}
          {dash && latest.length > 0 && (
            <div className="border-t border-gold/25 pt-4">
              <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-charcoal/70">
                Latest attempt per strategy
              </h4>
              <div className="space-y-1.5 text-xs">
                {latest.map((pl) => (
                  <div
                    key={pl.planId}
                    className={`flex items-center justify-between rounded-lg border px-2.5 py-1.5 ${
                      pl.planId === dash.activePlan?.planId
                        ? 'border-burgundy bg-burgundy/5 font-semibold'
                        : 'border-gold/20 bg-ivory/40'
                    }`}
                  >
                    <span className="truncate pr-2">{pl.strategyName}</span>
                    <Badge variant={pl.planId === dash.activePlan?.planId ? 'emerald' : 'neutral'}>
                      {pl.resilienceScore !== null ? `${pl.resilienceScore}%` : pl.solverStatus}
                    </Badge>
                  </div>
                ))}
              </div>
            </div>
          )}
        </Card>

        {/* Right: Scenario Results & Failed Case Inspector */}
        <Card className="p-5 lg:col-span-8">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="font-serif text-base font-semibold text-burgundy">
                Resilience Verification Results
              </h3>
              {dash?.activePlan && (
                <p className="text-xs text-charcoal/70">
                  Verified: {dash.activePlan.verifiedCount}/{dash.activePlan.totalScenarios} • Among verified cases, most moves:{' '}
                  {dash.activePlan.worstCaseRelocation ?? '—'} • Mean moves:{' '}
                  {dash.activePlan.meanRelocation ?? '—'}
                </p>
              )}
            </div>
            <div className="flex gap-1.5">
              {(['ALL', 'VERIFIED', 'FAILED', 'UNVERIFIED'] as const).map((st) => (
                <button
                  key={st}
                  type="button"
                  onClick={() => setFilterStatus(st)}
                  className={`rounded-md px-2.5 py-1 text-[11px] font-semibold ${
                    filterStatus === st
                      ? 'bg-burgundy text-ivory'
                      : 'border border-gold/30 bg-ivory/60 text-charcoal/75 hover:bg-ivory-dark'
                  }`}
                >
                  {st}
                </button>
              ))}
            </div>
          </div>

          {scenarioResults.length === 0 ? (
            <div className="py-12 text-center text-xs text-charcoal/65">
              Click <strong>Run Resilience Tests</strong> to evaluate contract scenarios in parallel.
            </div>
          ) : (
            <div className="mt-4 grid gap-2.5 sm:grid-cols-2">
              {filteredResults.map((sc) => (
                <button
                  key={sc.scenarioId}
                  type="button"
                  onClick={() => setSelectedScenario(sc)}
                  className={`flex items-start justify-between rounded-lg border p-3 text-left text-xs transition ${
                    selectedScenario?.scenarioId === sc.scenarioId
                      ? 'border-burgundy bg-burgundy/5'
                      : 'border-gold/25 bg-white hover:bg-ivory/40'
                  }`}
                >
                  <div className="pr-2">
                    <div className="font-semibold text-charcoal">{sc.scenarioName}</div>
                    <div className="mt-0.5 text-[11px] text-charcoal/65">
                      {sc.movedGuests !== null ? `${sc.movedGuests} guest(s) moved` : 'Infeasible'} •{' '}
                      {sc.executionTimeMs} ms
                    </div>
                  </div>
                  <Badge
                    variant={
                      sc.verificationStatus === 'VERIFIED'
                        ? 'emerald'
                        : sc.verificationStatus === 'FAILED'
                          ? 'critical'
                          : 'amber'
                    }
                  >
                    {sc.verificationStatus}
                  </Badge>
                </button>
              ))}
            </div>
          )}

          {selectedScenario && (
            <div className="mt-4 rounded-xl border border-gold/40 bg-ivory/60 p-4 text-xs">
              <div className="flex items-center justify-between">
                <h4 className="font-semibold text-burgundy">
                  Scenario Inspector: {selectedScenario.scenarioName} ({selectedScenario.scenarioId})
                </h4>
                <Badge
                  variant={selectedScenario.verificationStatus === 'VERIFIED' ? 'emerald' : 'critical'}
                >
                  {selectedScenario.solverStatus} / {selectedScenario.verificationStatus}
                </Badge>
              </div>
              {selectedScenario.failureReason && (
                <div className="mt-2 flex items-start gap-2 rounded bg-critical/10 p-2 text-critical">
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                  <div>
                    <div>{selectedScenario.failureReason}</div>
                    {selectedScenario.overflowSuggestion && (
                      <div className="mt-1 text-charcoal/80">{selectedScenario.overflowSuggestion}</div>
                    )}
                  </div>
                </div>
              )}
              {selectedScenario.relocations.length > 0 && (
                <div className="mt-2">
                  <div className="mb-1 font-semibold text-charcoal/75">
                    Guest Relocations ({selectedScenario.relocations.length}):
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {selectedScenario.relocations.slice(0, 14).map((rel) => (
                      <span
                        key={rel.guestId}
                        className="rounded border border-gold/30 bg-white px-2 py-0.5 font-mono text-[11px]"
                      >
                        {rel.guestName}: {rel.fromTableId} → {rel.toTableId}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </Card>
      </div>

      {/* Two Identical Weddings — Comparative Simulator (Section 9) */}
      <Card className="p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Scale className="h-5 w-5 text-burgundy" />
            <div>
              <h3 className="font-serif text-lg font-bold text-burgundy">
                Two Identical Weddings — Comparative Simulator
              </h3>
              <p className="text-xs text-charcoal/70">
                Same guest list, venue and recovery solver. A separation test may pick a different pair for each plan.
              </p>
            </div>
          </div>
          {comp && (
            <Badge variant={!identical && !incomplete && comp.hypothesisSupported ? 'emerald' : 'amber'}>
              {identical ? 'Same plan selected' : incomplete ? 'Incomplete evidence' : comp.hypothesisSupported ? (
                <>
                  <CheckCircle2 className="h-3.5 w-3.5" /> RAPID ahead on this run
                </>
              ) : (
                <>
                  <ShieldAlert className="h-3.5 w-3.5" /> Comparison complete
                </>
              )}
            </Badge>
          )}
        </div>

        {!comp ? (
          <div className="mt-4 rounded-xl border border-gold/30 bg-ivory/70 p-4">
            {!dash?.activePlan ? <p className="text-sm">Generate a RAPID plan first.</p> :
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div className="max-w-2xl">
                  <h4 className="text-sm font-semibold text-burgundy">Compare your active plan with a fresh comfort-first baseline</h4>
                  <p className="mt-1 text-xs leading-5 text-charcoal/75">
                    The baseline gets up to 20 seconds to find a valid plan. Both plans then face the same
                    disruptions. This refreshes the scores and certificate while keeping your seating assignments.
                  </p>
                  <p className="mt-2 text-xs font-medium text-burgundy" role="status">
                    {compare.isPending ? step : changed ? 'Run Resilience Tests to save the contract first.' :
                      'Keep this tab open while the comparison runs.'}
                  </p>
                </div>
                <button type="button" onClick={() => compare.mutate()} disabled={busy || changed}
                  className="rounded-lg bg-burgundy px-5 py-2.5 text-sm font-semibold text-ivory hover:bg-burgundy-dark disabled:opacity-50">
                  {compare.isPending ? 'Comparing…' : 'Build comparison'}
                </button>
              </div>}
            {compare.isError && <p role="alert" className="mt-3 text-sm text-critical">{compare.error.message}</p>}
          </div>
        ) : (
          <div className="mt-5 space-y-6">
            <div className="rounded-lg border border-gold/30 bg-ivory/70 p-3.5 text-xs text-charcoal">
              {identical ? 'RAPID selected the same plan as the baseline. These are not independent plans.' :
                incomplete ? 'Some scenarios remain unresolved. Compare verified counts before drawing conclusions.' :
                comp.summary}
            </div>

            {dash && <BudgetAdvisor key={comp.conventional.planId + comp.aasan.planId + dash.contract.maxExistingGuestRelocation}
              saved={dash.contract.maxExistingGuestRelocation} comp={comp} guests={dash.guestSummary.confirmed} />}
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-gold/30 bg-ivory text-[11px] font-semibold uppercase text-burgundy">
                  <tr>
                    <th className="px-4 py-2.5">Benchmark Metric</th>
                    <th className="px-4 py-2.5">Conventional Comfort-First</th>
                    <th className="px-4 py-2.5">AASAN RAPID</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gold/15">
                  <tr>
                    <td className="px-4 py-2 font-medium">Recovery Success Rate</td>
                    <td className="px-4 py-2 font-mono">{comp.conventional.recoverySuccessRate}% ({comp.conventional.verifiedScenarios}/{comp.conventional.totalScenarios})</td>
                    <td className="px-4 py-2 font-mono font-bold text-emerald-brand">{comp.aasan.recoverySuccessRate}% ({comp.aasan.verifiedScenarios}/{comp.aasan.totalScenarios})</td>
                  </tr>
                  <tr>
                    <td className="px-4 py-2 font-medium">Failed / unresolved</td>
                    <td className="px-4 py-2 font-mono">{comp.conventional.failedScenarios} / {comp.conventional.unverifiedScenarios}</td>
                    <td className="px-4 py-2 font-mono">{comp.aasan.failedScenarios} / {comp.aasan.unverifiedScenarios}</td>
                  </tr>
                  <tr>
                    <td className="px-4 py-2 font-medium">Mean moves (verified)</td>
                    <td className="px-4 py-2 font-mono">{comp.conventional.verifiedScenarios ? comp.conventional.meanGuestRelocation + ' moves' : '—'}</td>
                    <td className="px-4 py-2 font-mono font-bold text-burgundy">{comp.aasan.verifiedScenarios ? comp.aasan.meanGuestRelocation + ' moves' : '—'}</td>
                  </tr>
                  <tr>
                    <td className="px-4 py-2 font-medium">Most moves (verified)</td>
                    <td className="px-4 py-2 font-mono">{comp.conventional.verifiedScenarios ? comp.conventional.worstCaseRelocation + ' moves' : '—'}</td>
                    <td className="px-4 py-2 font-mono font-bold">{comp.aasan.verifiedScenarios ? comp.aasan.worstCaseRelocation + ' moves' : '—'}</td>
                  </tr>
                  <tr>
                    <td className="px-4 py-2 font-medium">Mandatory Violations</td>
                    <td className="px-4 py-2 font-mono">{comp.conventional.mandatoryViolations}</td>
                    <td className="px-4 py-2 font-mono text-emerald-brand">{comp.aasan.mandatoryViolations}</td>
                  </tr>
                  <tr>
                    <td className="px-4 py-2 font-medium">Initial Preference Cost</td>
                    <td className="px-4 py-2 font-mono">{comp.conventional.initialPreferenceCost}</td>
                    <td className="px-4 py-2 font-mono">{comp.aasan.initialPreferenceCost}</td>
                  </tr>
                  <tr>
                    <td className="px-4 py-2 font-medium">Planning / Mean Recovery Latency</td>
                    <td className="px-4 py-2 font-mono">{comp.conventional.planningLatencyMs} ms / {comp.conventional.meanRecoveryLatencyMs} ms</td>
                    <td className="px-4 py-2 font-mono">{comp.aasan.planningLatencyMs} ms / {comp.aasan.meanRecoveryLatencyMs} ms</td>
                  </tr>
                </tbody>
              </table>
            </div>

            {chartData.length > 0 && (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E5DEC9" />
                    <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} label={{ value: 'Guests Moved', angle: -90, position: 'insideLeft', fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="Conventional" fill="#9CA3AF" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="AASAN" fill="#722F37" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        )}
      </Card>
    </div>
  )
}
