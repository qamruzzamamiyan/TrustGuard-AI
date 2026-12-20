'use client'

import { motion } from 'framer-motion'
import { CircleCheck, CircleHelp, CircleX, FolderKanban, ShieldAlert, type LucideIcon } from 'lucide-react'
import { cn } from '@/lib/utils'
import type { CaseSummary, Decision } from '@/lib/types'

interface Stat {
  key: string
  label: string
  value: number
  caption: string
  share: number
  icon: LucideIcon
  iconTone: string
  barTone: string
  className?: string
}

const DECISION_STATS: { key: Decision; label: string; icon: LucideIcon; iconTone: string; barTone: string }[] = [
  { key: 'APPROVE', label: 'Approved', icon: CircleCheck, iconTone: 'bg-success/10 text-success', barTone: 'bg-success' },
  { key: 'REJECT', label: 'Rejected', icon: CircleX, iconTone: 'bg-destructive/10 text-destructive', barTone: 'bg-destructive' },
  { key: 'REQUEST_INFO', label: 'Info requested', icon: CircleHelp, iconTone: 'bg-warning/10 text-warning', barTone: 'bg-warning' },
  { key: 'ESCALATE', label: 'Escalated', icon: ShieldAlert, iconTone: 'bg-primary/10 text-primary', barTone: 'bg-primary' },
]

export function StatsGrid({ cases }: { cases: CaseSummary[] }) {
  const total = cases.length
  const pending = cases.filter((c) => c.status === 'PENDING').length
  const decided = total - pending
  const pct = (n: number) => (total ? Math.round((n / total) * 100) : 0)

  const stats: Stat[] = [
    {
      key: 'total',
      label: 'Total cases',
      value: total,
      caption: `${decided} decided · ${pending} pending`,
      share: pct(decided),
      icon: FolderKanban,
      iconTone: 'bg-info/10 text-info',
      barTone: 'bg-info',
      className: 'col-span-2 md:col-span-4 xl:col-span-1',
    },
    ...DECISION_STATS.map((d) => {
      const value = cases.filter((c) => c.status === d.key).length
      return { ...d, value, share: pct(value), caption: `${pct(value)}% of all cases` }
    }),
  ]

  return (
    <div className="grid grid-cols-2 gap-3 md:grid-cols-4 md:gap-4 xl:grid-cols-5">
      {stats.map((s, i) => (
        <motion.div
          key={s.key}
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: i * 0.05, duration: 0.35, ease: 'easeOut' }}
          className={cn(
            'flex h-full flex-col rounded-xl border border-border bg-card p-4 shadow-card transition-shadow duration-200 hover:shadow-elevated sm:p-5',
            s.className,
          )}
        >
          <div className="flex items-center justify-between gap-2">
            <p className="text-[13px] font-medium text-muted-foreground">{s.label}</p>
            <span className={cn('flex size-8 shrink-0 items-center justify-center rounded-lg', s.iconTone)}>
              <s.icon className="size-4" aria-hidden="true" />
            </span>
          </div>
          <p className="mt-4 text-3xl font-semibold tracking-tight text-foreground tabular-nums">{s.value}</p>
          <div className="mt-auto pt-4">
            <div
              className="h-1 overflow-hidden rounded-full bg-muted"
              role="img"
              aria-label={`${s.share}% of all cases`}
            >
              <motion.div
                className={cn('h-full rounded-full', s.barTone)}
                initial={{ width: 0 }}
                animate={{ width: `${s.share}%` }}
                transition={{ delay: 0.2 + i * 0.05, duration: 0.6, ease: 'easeOut' }}
              />
            </div>
            <p className="mt-2 text-xs text-muted-foreground tabular-nums">{s.caption}</p>
          </div>
        </motion.div>
      ))}
    </div>
  )
}
