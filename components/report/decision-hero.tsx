'use client'

import { motion } from 'framer-motion'
import { CheckCircle2, HelpCircle, ShieldAlert, XCircle, type LucideIcon } from 'lucide-react'
import { cn } from '@/lib/utils'
import { STATUS_LABEL, formatDateTime } from '@/lib/format'
import type { Decision, DecisionReport } from '@/lib/types'

const DECISION_STYLE: Record<Decision, { icon: LucideIcon; tone: string; bar: string; headline: string }> = {
  APPROVE: { icon: CheckCircle2, tone: 'bg-success/10 text-success', bar: 'bg-success', headline: 'Request approved' },
  REJECT: { icon: XCircle, tone: 'bg-destructive/10 text-destructive', bar: 'bg-destructive', headline: 'Request rejected' },
  REQUEST_INFO: { icon: HelpCircle, tone: 'bg-warning/10 text-warning', bar: 'bg-warning', headline: 'More information required' },
  ESCALATE: { icon: ShieldAlert, tone: 'bg-primary/10 text-primary', bar: 'bg-primary', headline: 'Escalated for human review' },
}

export function DecisionHero({ report }: { report: DecisionReport }) {
  const s = DECISION_STYLE[report.decision]
  const confidence = report.confidence !== undefined ? Math.round(report.confidence * 100) : null

  return (
    <motion.section
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35 }}
      className="overflow-hidden rounded-xl border border-border bg-card shadow-card"
      aria-labelledby="decision-heading"
    >
      <div className={cn('h-1', s.bar)} aria-hidden="true" />
      <div className="flex flex-col gap-6 p-5 sm:p-6 lg:flex-row lg:items-start">
        <div className="flex flex-1 gap-4">
          <motion.span
            initial={{ scale: 0.7, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            transition={{ type: 'spring', stiffness: 300, damping: 18, delay: 0.1 }}
            className={cn('flex size-12 shrink-0 items-center justify-center rounded-xl', s.tone)}
          >
            <s.icon className="size-6" aria-hidden="true" />
          </motion.span>
          <div className="min-w-0">
            <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">{report.simulated ? 'Simulated decision' : 'Final decision'}</p>
            <h2 id="decision-heading" className="mt-1 text-xl font-semibold tracking-tight text-foreground sm:text-2xl">
              {s.headline}
            </h2>
            <p className="mt-3 max-w-2xl text-[15px] leading-relaxed text-pretty text-foreground/85">
              {report.explanation}
            </p>
          </div>
        </div>

        <dl className="grid shrink-0 grid-cols-2 gap-x-6 gap-y-4 rounded-lg bg-muted/60 p-4 text-sm lg:w-72">
          <div>
            <dt className="text-xs text-muted-foreground">Status</dt>
            <dd className="mt-0.5 font-semibold text-foreground">{STATUS_LABEL[report.decision]}</dd>
          </div>
          <div>
            <dt className="text-xs text-muted-foreground">Reason code</dt>
            <dd className="mt-0.5 break-all font-mono text-[13px] font-medium text-foreground">{report.reasonCode}</dd>
          </div>
          <div>
            <dt className="text-xs text-muted-foreground">Confidence</dt>
            <dd className="mt-0.5 font-semibold text-foreground tabular-nums">
              {confidence !== null ? `${confidence}%` : 'Not reported'}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-muted-foreground">Analyzed</dt>
            <dd className="mt-0.5 text-foreground tabular-nums">{formatDateTime(report.analyzedAt)}</dd>
          </div>
        </dl>
      </div>
    </motion.section>
  )
}
