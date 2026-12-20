import { Briefing } from './Briefing'
import React, { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, Sparkles, ShieldAlert, X } from 'lucide-react'
import { api } from '../../services/api'
import type { AiActionProposal, AiInterpretResponse } from '../../types/aasaan'
import { Badge } from '../ui/Card'

const SAMPLE_HINGLISH =
  'Dadi ko heater ke paas bithana, Sharma uncle aur Verma uncle ek table par nahi hone chahiye. Gupta family ke chaar extra guests aa rahe hain.'

export const AiCoordinatorDrawer: React.FC<{
  eventId: string
  open: boolean
  onClose: () => void
}> = ({ eventId, open, onClose }) => {
  const queryClient = useQueryClient()
  const [instruction, setInstruction] = useState(SAMPLE_HINGLISH)
  const [result, setResult] = useState<AiInterpretResponse | null>(null)
  const [selectedIds, setSelectedIds] = useState<Record<string, boolean>>({})
  const [clarifiedGuests, setClarifiedGuests] = useState<Record<string, string>>({})
  const [applyStatus, setApplyStatus] = useState<string | null>(null)

  const interpretMutation = useMutation({
    mutationFn: (text: string) => api.interpretAi(eventId, text),
    onSuccess: (data) => {
      setResult(data)
      setApplyStatus(null)
      const init: Record<string, boolean> = {}
      for (const p of data.proposals) {
        init[p.proposalId] = p.action !== 'REQUEST_CLARIFICATION'
      }
      setSelectedIds(init)
    },
  })

  const applyProposals = async () => {
    if (!result) return
    setApplyStatus('Applying confirmed proposals...')
    try {
      let applied = 0
      for (const p of result.proposals) {
        if (!selectedIds[p.proposalId]) continue
        if (p.action === 'UPDATE_PREFERENCE') {
          const gid = clarifiedGuests[p.proposalId] || (p.payload.guestId as string) || p.matchedGuestIds[0]
          if (gid) {
            await api.updateGuest(eventId, gid, {
              warmthPreference: (p.payload.warmthPreference as 'HIGH') || undefined,
              mandatoryThermal: Boolean(p.payload.mandatoryThermal),
              accessibilityRequired: p.payload.accessibilityRequired ? true : undefined,
            })
            applied++
          }
        } else if (p.action === 'ADD_CONSTRAINT') {
          const gIds = p.matchedGuestIds.length >= 2 ? p.matchedGuestIds.slice(0, 2) : []
          if (gIds.length >= 2) {
            await api.addConstraint(eventId, {
              constraintId: `AI-${Date.now()}-${applied}`,
              type: (p.payload.type as 'SEPARATION' | 'GROUPING') || 'SEPARATION',
              guestIds: gIds,
              hard: true,
              weight: 20,
              description: p.summary,
              source: 'AI_COORDINATOR',
            })
            applied++
          }
        } else if (p.action === 'ADD_GUESTS') {
          const count = Number(p.payload.guestCount || 2)
          const famName = String(p.payload.familyName || 'Unexpected')
          const stamp = Date.now().toString().slice(-4)
          const newGuests = Array.from({ length: count }).map((_, i) => ({
            guestId: `GAI${stamp}${i + 1}`,
            name: `${famName} Guest ${i + 1}`,
            familyId: `FAM-AI-${famName.toUpperCase()}`,
            rsvpStatus: 'CONFIRMED' as const,
          }))
          await api.addGuests(eventId, newGuests)
          applied++
        }
      }
      await queryClient.invalidateQueries({ queryKey: ['event', eventId] })
      await queryClient.invalidateQueries({ queryKey: ['guests', eventId] })
      await queryClient.invalidateQueries({ queryKey: ['constraints', eventId] })
      setApplyStatus(`Applied ${applied} confirmed change(s). Re-run RAPID or Live Recovery to update seating.`)
    } catch (err) {
      setApplyStatus(`Error: ${err instanceof Error ? err.message : String(err)}`)
    }
  }

  if (!open) return null

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-charcoal/40 backdrop-blur-xs">
      <div className="flex h-full w-full max-w-lg flex-col border-l border-gold/30 bg-ivory shadow-2xl">
        <div className="flex items-center justify-between border-b border-gold/30 bg-burgundy px-5 py-4 text-ivory">
          <div className="flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-gold" />
            <div>
              <h2 className="font-serif text-lg font-semibold">AI Wedding Coordinator</h2>
              <p className="text-xs text-ivory/80">English / Hindi / Hinglish constraint translator</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-ivory/80 hover:bg-burgundy-dark hover:text-ivory"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto p-5">
          <Briefing eventId={eventId} />
          <div className="rounded-lg border border-gold/30 bg-white p-3">
            <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-burgundy">
              Instruction translator · rules
            </label>
            <textarea
              value={instruction}
              onChange={(e) => setInstruction(e.target.value)}
              rows={4}
              className="w-full rounded-lg border border-gold/40 bg-ivory/40 p-2.5 text-sm focus:border-burgundy focus:outline-none"
              placeholder="e.g., Dadi ko heater ke paas bithana..."
            />
            <div className="mt-2.5 flex items-center justify-between gap-2">
              <button
                type="button"
                onClick={() => setInstruction(SAMPLE_HINGLISH)}
                className="text-xs font-medium text-burgundy underline hover:text-burgundy-dark"
              >
                Load Hinglish Demo Prompt
              </button>
              <button
                type="button"
                onClick={() => interpretMutation.mutate(instruction)}
                disabled={interpretMutation.isPending || !instruction.trim()}
                className="rounded-lg bg-burgundy px-4 py-2 text-xs font-semibold text-ivory hover:bg-burgundy-dark disabled:opacity-50"
              >
                {interpretMutation.isPending ? 'Interpreting...' : 'Interpret Instruction'}
              </button>
            </div>
          </div>

          {interpretMutation.isError && (
            <div className="rounded-lg border border-critical/30 bg-critical/10 p-3 text-xs text-critical">
              {String(interpretMutation.error)}
            </div>
          )}

          {result && (
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wide text-charcoal/70">
                  Structured Proposals
                </span>
                <Badge variant="gold">{result.detectedLanguage}</Badge>
              </div>

              {result.proposals.map((p: AiActionProposal) => (
                <div key={p.proposalId} className="rounded-lg border border-gold/30 bg-white p-3.5 shadow-xs">
                  <div className="flex items-start justify-between gap-2">
                    <label className="flex items-start gap-2.5 text-sm font-medium text-charcoal">
                      <input
                        type="checkbox"
                        checked={Boolean(selectedIds[p.proposalId])}
                        onChange={(e) =>
                          setSelectedIds((prev) => ({ ...prev, [p.proposalId]: e.target.checked }))
                        }
                        className="mt-1 h-4 w-4 accent-burgundy"
                      />
                      <span>{p.summary}</span>
                    </label>
                    <Badge
                      variant={p.action === 'REQUEST_CLARIFICATION' ? 'amber' : 'burgundy'}
                    >
                      {p.action}
                    </Badge>
                  </div>

                  {p.ambiguousCandidates.length > 0 && (
                    <div className="mt-2.5 pl-6">
                      <label className="block text-xs text-charcoal/70 mb-1">
                        Resolve guest identity:
                      </label>
                      <select
                        value={clarifiedGuests[p.proposalId] || ''}
                        onChange={(e) => {
                          setClarifiedGuests((prev) => ({ ...prev, [p.proposalId]: e.target.value }))
                          if (e.target.value) {
                            setSelectedIds((prev) => ({ ...prev, [p.proposalId]: true }))
                          }
                        }}
                        className="w-full rounded border border-gold/40 bg-ivory px-2 py-1 text-xs"
                      >
                        <option value="">Select matching guest...</option>
                        {p.ambiguousCandidates.map((c) => (
                          <option key={c.guestId} value={c.guestId}>
                            {c.guestId} — {c.name} ({c.familyId})
                          </option>
                        ))}
                      </select>
                    </div>
                  )}
                </div>
              ))}

              <div className="rounded-lg border border-amber-brand/30 bg-amber-brand/5 p-3 text-xs text-charcoal/80">
                <div className="mb-1 flex items-center gap-1.5 font-semibold text-amber-brand">
                  <ShieldAlert className="h-4 w-4" /> AI Guardrails Active
                </div>
                <ul className="list-disc space-y-0.5 pl-4">
                  {result.guardrailNotes.map((g, i) => (
                    <li key={i}>{g}</li>
                  ))}
                </ul>
              </div>

              {applyStatus && (
                <div className="flex items-center gap-2 rounded-lg border border-emerald-brand/30 bg-emerald-brand/10 p-3 text-xs text-emerald-brand">
                  <CheckCircle2 className="h-4 w-4 shrink-0" />
                  <span>{applyStatus}</span>
                </div>
              )}

              <button
                type="button"
                onClick={applyProposals}
                className="w-full rounded-lg bg-gold py-2.5 text-sm font-semibold text-charcoal hover:bg-gold-light"
              >
                Confirm & Apply Selected Changes
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
