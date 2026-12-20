'use client'

import { useRouter } from 'next/navigation'
import Link from 'next/link'
import { ChevronRight } from 'lucide-react'
import { DecisionBadge } from './primitives'
import { formatDate } from '@/lib/format'
import type { CaseSummary } from '@/lib/types'

function initials(name: string) {
  const parts = name.trim().split(/\s+/)
  return ((parts[0]?.[0] ?? '') + (parts.length > 1 ? parts[parts.length - 1][0] : '')).toUpperCase()
}

const TH = 'px-5 py-3 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase'

export function CasesTable({
  cases,
  caption,
  compact = false,
}: {
  cases: CaseSummary[]
  caption: string
  /** Shows request type beneath the customer to fit narrower panels. */
  compact?: boolean
}) {
  const router = useRouter()

  return (
    <div className="overflow-x-auto">
      <table className={compact ? 'w-full min-w-[560px] text-sm' : 'w-full min-w-[680px] text-sm'}>
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr className="border-b border-border bg-muted/40 text-left">
            <th scope="col" className={TH}>Case ID</th>
            <th scope="col" className={TH}>Customer</th>
            {!compact && <th scope="col" className={TH}>Request type</th>}
            <th scope="col" className={TH}>Decision</th>
            <th scope="col" className={`${TH} text-right`}>Date</th>
            <th scope="col" className="w-12 py-3 pr-5"><span className="sr-only">Open</span></th>
          </tr>
        </thead>
        <tbody>
          {cases.map((c) => {
            const href = `/cases/${encodeURIComponent(c.id)}`
            return (
              <tr
                key={c.id}
                onClick={() => router.push(href)}
                className="group cursor-pointer border-b border-border transition-colors duration-150 last:border-0 hover:bg-accent/40"
              >
                <td className="px-5 py-4 align-middle">
                  <Link
                    href={href}
                    onClick={(e) => e.stopPropagation()}
                    className="font-mono text-[13px] font-medium whitespace-nowrap text-foreground outline-none group-hover:text-accent-foreground focus-visible:underline"
                  >
                    {c.id}
                  </Link>
                </td>
                <td className="px-5 py-4 align-middle">
                  <span className="flex items-center gap-3">
                    <span
                      className="flex size-8 shrink-0 items-center justify-center rounded-full bg-secondary text-[11px] font-semibold text-secondary-foreground"
                      aria-hidden="true"
                    >
                      {initials(c.customerName)}
                    </span>
                    <span className="flex min-w-0 flex-col">
                      <span className="font-medium whitespace-nowrap text-foreground">{c.customerName}</span>
                      {compact && (
                        <span className="text-xs whitespace-nowrap text-muted-foreground">{c.requestType}</span>
                      )}
                    </span>
                  </span>
                </td>
                {!compact && (
                  <td className="px-5 py-4 align-middle whitespace-nowrap text-muted-foreground">{c.requestType}</td>
                )}
                <td className="px-5 py-4 align-middle"><DecisionBadge status={c.status} /></td>
                <td className="px-5 py-4 text-right align-middle whitespace-nowrap text-muted-foreground tabular-nums">
                  {formatDate(c.date)}
                </td>
                <td className="py-4 pr-5 text-right align-middle">
                  <ChevronRight
                    className="ml-auto size-4 text-muted-foreground/50 transition-all duration-150 group-hover:translate-x-0.5 group-hover:text-accent-foreground"
                    aria-hidden="true"
                  />
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
