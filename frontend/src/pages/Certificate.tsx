import React from 'react'
import { useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { AlertTriangle, Award, Download, Printer } from 'lucide-react'
import { api } from '../services/api'
import { Badge, Card } from '../components/ui/Card'

export const Certificate: React.FC = () => {
  const { eventId = '' } = useParams()

  const { data: certs = [], isLoading } = useQuery({
    queryKey: ['certificates', eventId],
    queryFn: () => api.listCertificates(eventId),
    enabled: Boolean(eventId),
  })

  const cert = certs[0] || null

  const downloadJson = () => {
    if (!cert) return
    const blob = new Blob([JSON.stringify(cert, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${cert.certificateId}.json`
    a.click()
    URL.revokeObjectURL(url)
  }

  if (isLoading) {
    return <div className="py-12 text-center text-sm text-charcoal/70">Loading resilience certificate...</div>
  }

  if (!cert) {
    return (
      <Card className="p-8 text-center">
        <Award className="mx-auto h-10 w-10 text-gold-dark" />
        <h2 className="mt-3 font-serif text-xl font-bold text-burgundy">No Resilience Certificate Yet</h2>
        <p className="mt-1 text-xs text-charcoal/70">
          Generate a RAPID seating plan or run Resilience Tests in the Resilience Laboratory to issue a verified certificate.
        </p>
      </Card>
    )
  }

  return (
    <div className="space-y-5">
      <div className="no-print flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-serif text-xl font-bold text-burgundy">Seating Resilience Certificate</h2>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={downloadJson}
            className="inline-flex items-center gap-1.5 rounded-lg border border-gold bg-white px-3.5 py-2 text-xs font-semibold text-burgundy hover:bg-ivory-dark"
          >
            <Download className="h-3.5 w-3.5" /> Export JSON
          </button>
          <button
            type="button"
            onClick={() => window.print()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-burgundy px-3.5 py-2 text-xs font-semibold text-ivory hover:bg-burgundy-dark"
          >
            <Printer className="h-3.5 w-3.5" /> Print / Save PDF
          </button>
        </div>
      </div>

      {cert.outdated && (
        <div className="flex items-center gap-2 rounded-xl border border-amber-brand/40 bg-amber-brand/10 p-4 text-xs text-amber-brand">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>
            <strong>Certificate Outdated:</strong> Guest, venue, or constraint inputs changed (Input v{cert.currentInputVersion} vs verified Input v{cert.inputVersion}). Re-run Resilience Tests to issue an updated certificate.
          </span>
        </div>
      )}

      {/* Certificate Document (Section 8) */}
      <div className="rounded-2xl border-2 border-gold bg-white p-8 shadow-md">
        <div className="border-b-2 border-gold/40 pb-5">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <div className="text-xs font-semibold uppercase tracking-widest text-gold-dark">
                AASAN AI — RESILIENCE CERTIFICATE
              </div>
              <h1 className="mt-1 font-serif text-2xl font-bold text-burgundy">
                {cert.eventName}
              </h1>
              <p className="mt-1 text-xs text-charcoal/70">
                Certificate ID: <span className="font-mono">{cert.certificateId}</span> • Plan ID:{' '}
                <span className="font-mono">{cert.planId}</span> (v{cert.planVersion}) • Input v{cert.inputVersion}
              </p>
            </div>
            <Badge
              variant={
                cert.status === 'FULLY SATISFIED'
                  ? 'emerald'
                  : cert.status === 'PARTIALLY SATISFIED'
                    ? 'amber'
                    : 'critical'
              }
              className="px-4 py-1.5 text-sm"
            >
              {cert.status}
            </Badge>
          </div>
        </div>

        <div className="mt-6 grid gap-4 sm:grid-cols-4">
          <div className="rounded-xl border border-gold/25 bg-ivory/60 p-4">
            <div className="text-[11px] uppercase text-charcoal/65">Confirmed Guests</div>
            <div className="mt-1 font-serif text-2xl font-bold text-burgundy">{cert.confirmedGuests}</div>
          </div>
          <div className="rounded-xl border border-gold/25 bg-ivory/60 p-4">
            <div className="text-[11px] uppercase text-charcoal/65">Available / Reserve</div>
            <div className="mt-1 font-serif text-2xl font-bold text-charcoal">
              {cert.availableCapacity} / <span className="text-gold-dark">{cert.strategicReserveCapacity}</span>
            </div>
          </div>
          <div className="rounded-xl border border-gold/25 bg-ivory/60 p-4">
            <div className="text-[11px] uppercase text-charcoal/65">Scenario Coverage R(x)</div>
            <div className="mt-1 font-serif text-2xl font-bold text-emerald-brand">{cert.resilienceScore}%</div>
          </div>
          <div className="rounded-xl border border-gold/25 bg-ivory/60 p-4">
            <div className="text-[11px] uppercase text-charcoal/65">Worst-Case Relocation</div>
            <div className="mt-1 font-serif text-2xl font-bold text-burgundy">{cert.worstCaseRelocation}</div>
          </div>
        </div>

        <div className="mt-6 grid gap-6 md:grid-cols-2 text-xs">
          <div className="space-y-2 rounded-xl border border-gold/25 p-4">
            <h3 className="font-serif text-sm font-semibold text-burgundy">Verification Breakdown</h3>
            <div className="flex justify-between">
              <span>Contract scenarios evaluated</span>
              <span className="font-mono font-semibold">{cert.totalScenarios}</span>
            </div>
            <div className="flex justify-between">
              <span>Verified within relocation budget</span>
              <span className="font-mono font-semibold text-emerald-brand">{cert.verifiedScenarios}</span>
            </div>
            <div className="flex justify-between">
              <span>Failed (infeasible or exceeded budget)</span>
              <span className="font-mono font-semibold text-critical">{cert.failedScenarios}</span>
            </div>
            <div className="flex justify-between">
              <span>Unverified (timeout)</span>
              <span className="font-mono font-semibold text-amber-brand">{cert.unverifiedScenarios}</span>
            </div>
            <div className="flex justify-between border-t border-gold/20 pt-2">
              <span>Mandatory violations in accepted plans</span>
              <span className="font-mono font-bold text-emerald-brand">{cert.mandatoryViolations}</span>
            </div>
            <div className="flex justify-between">
              <span>Locked assignments modified</span>
              <span className="font-mono font-bold text-emerald-brand">{cert.lockedAssignmentsModified}</span>
            </div>
          </div>

          <div className="space-y-2 rounded-xl border border-gold/25 p-4">
            <h3 className="font-serif text-sm font-semibold text-burgundy">Solver & Contract Settings</h3>
            {Object.entries(cert.solverSettings).map(([k, v]) => (
              <div key={k} className="flex justify-between">
                <span className="text-charcoal/70">{k}</span>
                <span className="font-mono font-medium">{String(v)}</span>
              </div>
            ))}
            {Object.entries(cert.contractSummary).map(([k, v]) => (
              <div key={k} className="flex justify-between">
                <span className="text-charcoal/70">{k}</span>
                <span className="font-mono font-medium">{String(v)}</span>
              </div>
            ))}
          </div>
        </div>

        <p className="mt-6 border-t border-gold/25 pt-4 text-[11px] text-charcoal/65">
          Critical verification rule: This certificate applies strictly to the {cert.totalScenarios} explicit scenarios evaluated on Plan v{cert.planVersion} and Input Configuration v{cert.inputVersion}. Any change to venue layout, guest list, or hard constraints requires recomputation.
        </p>
      </div>
    </div>
  )
}
