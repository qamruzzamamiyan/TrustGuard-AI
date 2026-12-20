import { AlertTriangle, ArrowLeftRight, CheckCircle2, ClipboardList, Database, MessageSquareQuote, UserCheck } from 'lucide-react'
import { cn } from '@/lib/utils'
import { Panel, PanelHeader } from '@/components/shared/primitives'
import { STAGES, SourceBadge, VerificationBadge } from '@/components/shared/verification'
import type { DecisionReport } from '@/lib/types'

function EvidenceRef({ id }: { id?: string }) {
  if (!id) return null
  return (
    <a
      href={`#evidence-${id}`}
      className="rounded bg-muted px-1.5 py-0.5 font-mono text-[11px] text-muted-foreground hover:bg-accent hover:text-accent-foreground"
    >
      {id}
    </a>
  )
}

export function HumanReviewCallout({ review }: { review: DecisionReport['humanReview'] }) {
  if (!review.recommended && !review.reason) return null
  return (
    <div
      role="note"
      className={cn(
        'flex gap-3 rounded-xl border p-4',
        review.recommended ? 'border-primary/25 bg-accent' : 'border-border bg-card',
      )}
    >
      <UserCheck className={cn('mt-0.5 size-5 shrink-0', review.recommended ? 'text-primary' : 'text-muted-foreground')} aria-hidden="true" />
      <div>
        <p className="text-sm font-semibold text-foreground">
          {review.recommended ? 'Human review recommended' : 'Reviewer note'}
        </p>
        {review.reason && <p className="mt-1 text-[13px] leading-relaxed text-muted-foreground">{review.reason}</p>}
      </div>
    </div>
  )
}

export function StageSummary({ stages }: { stages: DecisionReport['stages'] }) {
  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
      {STAGES.map((meta) => {
        const stage = stages.find((s) => s.key === meta.key)
        return (
          <div key={meta.key} className="rounded-xl border border-border bg-card p-4 shadow-card">
            <div className="flex items-center justify-between gap-2">
              <meta.icon className="size-4 text-muted-foreground" aria-hidden="true" />
              {stage ? <VerificationBadge status={stage.status} /> : <span className="text-xs text-muted-foreground">Not reported</span>}
            </div>
            <p className="mt-3 text-[13px] font-medium text-foreground">{meta.label}</p>
            <p className="mt-0.5 text-xs leading-relaxed text-muted-foreground">{stage?.summary ?? 'The service did not return a result for this stage.'}</p>
          </div>
        )
      })}
    </div>
  )
}

export function FactsVsClaims({ report }: { report: DecisionReport }) {
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Panel>
        <PanelHeader title="Verified facts" description="Confirmed against official records" />
        {report.verifiedFacts.length === 0 ? (
          <p className="px-5 py-6 text-sm text-muted-foreground">No facts could be verified from the supplied records.</p>
        ) : (
          <ul className="flex flex-col">
            {report.verifiedFacts.map((f, i) => (
              <li key={i} className="flex gap-3 border-b border-border px-5 py-3 last:border-0">
                <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-success" aria-hidden="true" />
                <p className="flex-1 text-[13px] leading-relaxed text-foreground">{f.statement}</p>
                <EvidenceRef id={f.evidenceId} />
              </li>
            ))}
          </ul>
        )}
      </Panel>

      <Panel className="border-dashed">
        <PanelHeader title="Customer claims" description="Statements from the customer message" />
        {report.customerClaims.length === 0 ? (
          <p className="px-5 py-6 text-sm text-muted-foreground">No distinct claims were extracted.</p>
        ) : (
          <ul className="flex flex-col">
            {report.customerClaims.map((c, i) => (
              <li key={i} className="flex flex-col gap-2 border-b border-border px-5 py-3 last:border-0 sm:flex-row sm:items-start">
                <MessageSquareQuote className="mt-0.5 hidden size-4 shrink-0 text-muted-foreground sm:block" aria-hidden="true" />
                <div className="min-w-0 flex-1">
                  <p className="text-[13px] leading-relaxed text-foreground italic">“{c.statement}”</p>
                  {c.note && <p className="mt-1 text-xs text-muted-foreground">{c.note}</p>}
                  {!!c.evidenceIds?.length && <p className="mt-1 font-mono text-[11px] text-muted-foreground break-all">Claim references: {c.evidenceIds.join(', ')}</p>}
                </div>
                <div className="flex shrink-0 items-center gap-1.5">
                  <VerificationBadge status={c.status} />
                  <EvidenceRef id={c.evidenceId} />
                </div>
              </li>
            ))}
          </ul>
        )}
      </Panel>
    </div>
  )
}

export function Inconsistencies({ items }: { items: DecisionReport['inconsistencies'] }) {
  if (items.length === 0) return null
  return (
    <Panel className="border-destructive/25">
      <PanelHeader title="Inconsistency detected" description="Unsupported claims or material inconsistencies from the engine" />
      <div className="flex flex-col gap-4 p-5">
        {items.map((item, i) => (
          <div key={i} className="flex flex-col gap-3">
            <p className="flex items-center gap-2 text-sm font-medium text-foreground">
              <AlertTriangle className="size-4 text-destructive" aria-hidden="true" />
              {item.description}
            </p>
            {(item.customerStatement || item.recordStatement) && (
              <div className="grid items-stretch gap-2 md:grid-cols-[1fr_auto_1fr]">
                <div className="rounded-lg border border-dashed border-warning/40 bg-warning/5 p-3">
                  <p className="text-[11px] font-semibold tracking-wide text-warning uppercase">Customer says</p>
                  <p className="mt-1 text-[13px] leading-relaxed text-foreground">{item.customerStatement ?? '—'}</p>
                </div>
                <div className="flex items-center justify-center text-muted-foreground">
                  <ArrowLeftRight className="size-4 rotate-90 md:rotate-0" aria-hidden="true" />
                </div>
                <div className="rounded-lg border border-success/30 bg-success/5 p-3">
                  <p className="flex items-center justify-between text-[11px] font-semibold tracking-wide text-success uppercase">
                    Official record
                    <EvidenceRef id={item.evidenceId} />
                  </p>
                  <p className="mt-1 text-[13px] leading-relaxed text-foreground">{item.recordStatement ?? '—'}</p>
                </div>
              </div>
            )}
          </div>
        ))}
      </div>
    </Panel>
  )
}

export function MissingFields({ fields }: { fields: string[] }) {
  if (fields.length === 0) return null
  return (
    <Panel className="border-warning/30">
      <PanelHeader title="Missing information" description="Required before a final decision can be made" />
      <ul className="flex flex-col gap-2 p-5">
        {fields.map((f) => (
          <li key={f} className="flex items-center gap-3 rounded-lg bg-warning/5 px-3 py-2 text-[13px] text-foreground">
            <ClipboardList className="size-4 shrink-0 text-warning" aria-hidden="true" />
            {f}
          </li>
        ))}
      </ul>
    </Panel>
  )
}

export function EvidenceTable({ evidence }: { evidence: DecisionReport['evidence'] }) {
  return (
    <Panel>
      <PanelHeader title="Evidence" description="Every source referenced in this decision" />
      {evidence.length === 0 ? (
        <div className="flex items-center gap-3 px-5 py-6 text-sm text-muted-foreground">
          <Database className="size-4" aria-hidden="true" />
          No evidence was returned.
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[560px] text-sm">
            <caption className="sr-only">Evidence referenced in this decision</caption>
            <thead>
              <tr className="border-b border-border text-left text-xs text-muted-foreground">
                <th scope="col" className="px-5 py-2.5 font-medium">Evidence ID</th>
                <th scope="col" className="px-5 py-2.5 font-medium">Source</th>
                <th scope="col" className="px-5 py-2.5 font-medium">Document</th>
                <th scope="col" className="px-5 py-2.5 font-medium">Excerpt</th>
              </tr>
            </thead>
            <tbody>
              {evidence.map((e) => (
                <tr key={e.id} id={`evidence-${e.id}`} className="scroll-mt-24 border-b border-border last:border-0 target:bg-accent/60">
                  <td className="px-5 py-3 font-mono text-[12px] font-medium whitespace-nowrap text-foreground">{e.id}</td>
                  <td className="px-5 py-3"><SourceBadge type={e.sourceType} /></td>
                  <td className="px-5 py-3 text-[13px] text-foreground">{e.label}</td>
                  <td className="px-5 py-3 text-[13px] leading-relaxed text-muted-foreground">{e.excerpt ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Panel>
  )
}
