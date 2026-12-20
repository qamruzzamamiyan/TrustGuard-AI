import Link from 'next/link'
import { AlertTriangle, FlaskConical, type LucideIcon } from 'lucide-react'
import { cn } from '@/lib/utils'
import { STATUS_LABEL } from '@/lib/format'
import type { CaseStatus } from '@/lib/types'

export function Panel({
  className,
  children,
  ...props
}: React.ComponentProps<'section'>) {
  return (
    <section
      className={cn('rounded-xl border border-border bg-card shadow-card', className)}
      {...props}
    >
      {children}
    </section>
  )
}

export function PanelHeader({
  title,
  description,
  action,
}: {
  title: string
  description?: string
  action?: React.ReactNode
}) {
  return (
    <div className="flex items-start justify-between gap-4 border-b border-border px-5 py-4">
      <div className="min-w-0">
        <h2 className="text-sm font-semibold text-foreground">{title}</h2>
        {description && <p className="mt-0.5 text-[13px] text-muted-foreground">{description}</p>}
      </div>
      {action}
    </div>
  )
}

export function PageHeader({
  title,
  description,
  eyebrow,
  actions,
}: {
  title: string
  description?: string
  eyebrow?: React.ReactNode
  actions?: React.ReactNode
}) {
  return (
    <div className="mb-8 flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        {eyebrow && <div className="mb-3">{eyebrow}</div>}
        <h1 className="text-2xl leading-tight font-semibold tracking-tight text-balance text-foreground sm:text-3xl">
          {title}
        </h1>
        {description && (
          <p className="mt-2 max-w-xl text-[15px] leading-relaxed text-pretty text-muted-foreground">
            {description}
          </p>
        )}
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </div>
  )
}

const STATUS_STYLES: Record<CaseStatus, string> = {
  APPROVE: 'bg-success/10 text-success ring-success/20',
  REJECT: 'bg-destructive/10 text-destructive ring-destructive/20',
  REQUEST_INFO: 'bg-warning/10 text-warning ring-warning/25',
  ESCALATE: 'bg-primary/10 text-accent-foreground ring-primary/20',
  PENDING: 'bg-muted text-muted-foreground ring-border',
}

const STATUS_DOT: Record<CaseStatus, string> = {
  APPROVE: 'bg-success',
  REJECT: 'bg-destructive',
  REQUEST_INFO: 'bg-warning',
  ESCALATE: 'bg-primary',
  PENDING: 'bg-muted-foreground',
}

export function DecisionBadge({ status, className }: { status: CaseStatus; className?: string }) {
  return (
    <span
      className={cn(
        'inline-flex h-6 items-center gap-1.5 rounded-full px-2.5 text-[11px] font-semibold tracking-wide uppercase ring-1 ring-inset whitespace-nowrap',
        STATUS_STYLES[status],
        className,
      )}
    >
      <span className={cn('size-1.5 rounded-full', STATUS_DOT[status])} aria-hidden="true" />
      {STATUS_LABEL[status]}
    </span>
  )
}

export function SampleDataBanner({ className }: { className?: string }) {
  return (
    <div
      role="note"
      className={cn(
        'flex flex-col gap-2 rounded-xl border border-warning/25 bg-warning/5 px-4 py-3 text-sm sm:flex-row sm:items-center sm:justify-between',
        className,
      )}
    >
      <p className="flex items-start gap-2.5 text-foreground">
        <FlaskConical className="mt-0.5 size-4 shrink-0 text-warning" aria-hidden="true" />
        <span>
          <span className="font-semibold">Sample data.</span>{' '}
          <span className="text-muted-foreground">
            These records are illustrative fixtures, not AI decisions. Connect your backend to see live results.
          </span>
        </span>
      </p>
      <Link
        href="/settings"
        className="shrink-0 text-sm font-medium text-accent-foreground underline-offset-4 hover:underline"
      >
        Configure API
      </Link>
    </div>
  )
}

/**
 * Reports configuration state only. It never claims the backend is live,
 * because no health check result is available here.
 */
export function SystemStatus({ connected, local = false }: { connected: boolean; local?: boolean }) {
  return (
    <span
      role="status"
      className="inline-flex h-7 items-center gap-2 rounded-full border border-border bg-card px-3 text-xs font-medium text-foreground shadow-card"
    >
      <span className="relative flex size-2" aria-hidden="true">
        <span
          className={cn(
            'absolute inset-0 rounded-full animate-status-ping',
            connected ? 'bg-success' : 'bg-warning',
          )}
        />
        <span className={cn('relative size-2 rounded-full', connected ? 'bg-success' : 'bg-warning')} />
      </span>
      {local ? (connected ? 'Engine connected' : 'Engine connection') : connected ? 'Backend configured' : 'Sample mode'}
      <span className="text-muted-foreground">·</span>
      <span className="text-muted-foreground">{local ? 'Local simulation' : connected ? 'Live API' : 'No backend connected'}</span>
    </span>
  )
}

export function SampleTag() {
  return (
    <span className="inline-flex items-center gap-1 rounded-md bg-warning/10 px-1.5 py-0.5 text-[11px] font-semibold tracking-wide text-warning uppercase ring-1 ring-warning/25 ring-inset">
      <FlaskConical className="size-3" aria-hidden="true" />
      Sample
    </span>
  )
}

export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
}: {
  icon: LucideIcon
  title: string
  description: string
  action?: React.ReactNode
}) {
  return (
    <div className="flex flex-col items-center justify-center px-6 py-14 text-center">
      <span className="flex size-11 items-center justify-center rounded-xl bg-muted text-muted-foreground">
        <Icon className="size-5" aria-hidden="true" />
      </span>
      <h3 className="mt-4 text-sm font-semibold text-foreground">{title}</h3>
      <p className="mt-1 max-w-sm text-sm leading-relaxed text-muted-foreground">{description}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}

export function ErrorState({
  title = 'Something went wrong',
  message,
  action,
}: {
  title?: string
  message: string
  action?: React.ReactNode
}) {
  return (
    <div role="alert" className="flex flex-col items-center justify-center px-6 py-14 text-center">
      <span className="flex size-11 items-center justify-center rounded-xl bg-destructive/10 text-destructive">
        <AlertTriangle className="size-5" aria-hidden="true" />
      </span>
      <h3 className="mt-4 text-sm font-semibold text-foreground">{title}</h3>
      <p className="mt-1 max-w-md text-sm leading-relaxed text-muted-foreground">{message}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn('animate-pulse rounded-md bg-muted', className)} />
}
