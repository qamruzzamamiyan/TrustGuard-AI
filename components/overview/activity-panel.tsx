import Link from 'next/link'
import { CheckCircle2, FileInput, HelpCircle, ShieldAlert, Activity } from 'lucide-react'
import { cn } from '@/lib/utils'
import { formatDateTime } from '@/lib/format'
import { EmptyState } from '@/components/shared/primitives'
import type { ActivityItem } from '@/lib/types'

const KIND = {
  submitted: { icon: FileInput, tone: 'bg-info/10 text-info' },
  decided: { icon: CheckCircle2, tone: 'bg-success/10 text-success' },
  escalated: { icon: ShieldAlert, tone: 'bg-primary/10 text-primary' },
  info_requested: { icon: HelpCircle, tone: 'bg-warning/10 text-warning' },
} as const

export function ActivityPanel({ items }: { items: ActivityItem[] }) {
  if (items.length === 0) {
    return (
      <EmptyState
        icon={Activity}
        title="No recent activity"
        description="Decisions and submissions will appear here as cases are processed."
      />
    )
  }

  return (
    <ol className="flex flex-col px-5 py-2">
      {items.map((item, i) => {
        const k = KIND[item.kind]
        return (
          <li key={item.id} className="relative flex gap-3 py-3">
            {i < items.length - 1 && (
              <span className="absolute top-11 bottom-0 left-3.5 w-px bg-border" aria-hidden="true" />
            )}
            <span className={cn('flex size-7 shrink-0 items-center justify-center rounded-full', k.tone)}>
              <k.icon className="size-3.5" aria-hidden="true" />
            </span>
            <div className="min-w-0 flex-1">
              <p className="text-[13px] leading-relaxed text-foreground">{item.message}</p>
              <p className="mt-0.5 flex items-center gap-1.5 text-xs text-muted-foreground">
                <Link
                  href={`/cases/${item.caseId}`}
                  className="font-mono font-medium hover:text-accent-foreground"
                >
                  {item.caseId}
                </Link>
                <span aria-hidden="true">·</span>
                <time dateTime={item.at}>{formatDateTime(item.at)}</time>
              </p>
            </div>
          </li>
        )
      })}
    </ol>
  )
}
