import React from 'react'

export function Card({
  children,
  className = '',
}: {
  children: React.ReactNode
  className?: string
}) {
  return (
    <div
      className={`rounded-xl border border-gold/30 bg-white/90 shadow-sm backdrop-blur-sm ${className}`}
    >
      {children}
    </div>
  )
}

export function Badge({
  children,
  variant = 'neutral',
  className = '',
}: {
  children: React.ReactNode
  variant?: 'burgundy' | 'gold' | 'emerald' | 'amber' | 'critical' | 'neutral' | 'blue'
  className?: string
}) {
  const styles: Record<string, string> = {
    burgundy: 'bg-burgundy/10 text-burgundy border-burgundy/30',
    gold: 'bg-gold/15 text-gold-dark border-gold/40',
    emerald: 'bg-emerald-brand/10 text-emerald-brand border-emerald-brand/30',
    amber: 'bg-amber-brand/10 text-amber-brand border-amber-brand/30',
    critical: 'bg-critical/10 text-critical border-critical/30',
    blue: 'bg-blue-50 text-blue-700 border-blue-200',
    neutral: 'bg-ivory-dark text-charcoal/80 border-charcoal/15',
  }
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium ${styles[variant]} ${className}`}
    >
      {children}
    </span>
  )
}
