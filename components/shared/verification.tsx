import {
  AlertOctagon,
  BookOpenCheck,
  CheckCircle2,
  CircleDashed,
  HelpCircle,
  MessageSquareQuote,
  Receipt,
  ScrollText,
  XCircle,
  type LucideIcon,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import type { SourceType, StageKey, VerificationStatus } from '@/lib/types'

export const STAGES: { key: StageKey; label: string; description: string; icon: LucideIcon }[] = [
  { key: 'policy', label: 'Policy verification', description: 'Match request to applicable policy clauses', icon: BookOpenCheck },
  { key: 'transaction', label: 'Transaction verification', description: 'Confirm orders, payments and delivery records', icon: Receipt },
  { key: 'claim', label: 'Customer claim verification', description: 'Check each customer statement against records', icon: MessageSquareQuote },
  { key: 'exception', label: 'Exception verification', description: 'Look up approved overrides in the register', icon: ScrollText },
]

export const VERIFICATION_META: Record<
  VerificationStatus,
  { label: string; icon: LucideIcon; className: string }
> = {
  supported: { label: 'Supported', icon: CheckCircle2, className: 'bg-success/10 text-success ring-success/20' },
  unsupported: { label: 'Unsupported', icon: HelpCircle, className: 'bg-warning/10 text-warning ring-warning/25' },
  unverifiable: { label: 'Unverifiable', icon: HelpCircle, className: 'bg-warning/10 text-warning ring-warning/25' },
  not_required: { label: 'Not required', icon: CircleDashed, className: 'bg-muted text-muted-foreground ring-border' },
  verified: { label: 'Verified', icon: CheckCircle2, className: 'bg-success/10 text-success ring-success/20' },
  unverified: { label: 'Unverified', icon: HelpCircle, className: 'bg-warning/10 text-warning ring-warning/25' },
  contradicted: { label: 'Contradicted', icon: XCircle, className: 'bg-destructive/10 text-destructive ring-destructive/20' },
  not_provided: { label: 'No records supplied', icon: CircleDashed, className: 'bg-muted text-muted-foreground ring-border' },
  error: { label: 'Evaluation failed', icon: AlertOctagon, className: 'bg-destructive/10 text-destructive ring-destructive/20' },
}

export function VerificationBadge({ status, className }: { status: VerificationStatus; className?: string }) {
  const m = VERIFICATION_META[status]
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-xs font-medium whitespace-nowrap ring-1 ring-inset',
        m.className,
        className,
      )}
    >
      <m.icon className="size-3" aria-hidden="true" />
      {m.label}
    </span>
  )
}

export const SOURCE_META: Record<SourceType, { label: string; className: string; official: boolean }> = {
  policy: { label: 'Policy', className: 'bg-info/10 text-info', official: true },
  transaction: { label: 'Transaction', className: 'bg-primary/10 text-accent-foreground', official: true },
  exception: { label: 'Exception', className: 'bg-secondary text-secondary-foreground', official: true },
  customer_claim: { label: 'Customer claim', className: 'bg-warning/10 text-warning', official: false },
}

export function SourceBadge({ type }: { type: SourceType }) {
  const m = SOURCE_META[type]
  return (
    <span className={cn('inline-flex rounded px-1.5 py-0.5 text-[11px] font-medium whitespace-nowrap', m.className)}>
      {m.label}
    </span>
  )
}
