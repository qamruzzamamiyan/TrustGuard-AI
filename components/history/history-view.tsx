'use client'

import { useMemo, useState } from 'react'
import { FilePlus2, Search, SearchX, X } from 'lucide-react'
import { cn } from '@/lib/utils'
import { STATUS_LABEL } from '@/lib/format'
import { useCases } from '@/hooks/use-cases'
import {
  EmptyState,
  ErrorState,
  PageHeader,
  Panel,
  SampleDataBanner,
  Skeleton,
} from '@/components/shared/primitives'
import { LinkButton, actionClasses } from '@/components/shared/link-button'
import { CasesTable } from '@/components/shared/cases-table'
import type { CaseStatus } from '@/lib/types'

const FILTERS: (CaseStatus | 'ALL')[] = ['ALL', 'APPROVE', 'REJECT', 'REQUEST_INFO', 'ESCALATE', 'PENDING']

export function HistoryView() {
  const { data, error, isLoading, mutate } = useCases()
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState<CaseStatus | 'ALL'>('ALL')
  const [requestType, setRequestType] = useState('ALL')

  const cases = data?.cases ?? []
  const requestTypes = useMemo(() => Array.from(new Set(cases.map((c) => c.requestType))).sort(), [cases])

  const counts = useMemo(() => {
    const map = new Map<string, number>([['ALL', cases.length]])
    cases.forEach((c) => map.set(c.status, (map.get(c.status) ?? 0) + 1))
    return map
  }, [cases])

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    return cases.filter(
      (c) =>
        (status === 'ALL' || c.status === status) &&
        (requestType === 'ALL' || c.requestType === requestType) &&
        (!q ||
          c.id.toLowerCase().includes(q) ||
          c.customerName.toLowerCase().includes(q) ||
          c.requestType.toLowerCase().includes(q) ||
          c.reasonCode?.toLowerCase().includes(q)),
    )
  }, [cases, query, status, requestType])

  const hasFilters = query !== '' || status !== 'ALL' || requestType !== 'ALL'
  const reset = () => {
    setQuery('')
    setStatus('ALL')
    setRequestType('ALL')
  }

  return (
    <>
      <PageHeader
        title="Case history"
        description="Search and review every request evaluated by TrustGuard."
        actions={
          <LinkButton href="/cases/new">
            <FilePlus2 aria-hidden="true" />
            New case
          </LinkButton>
        }
      />

      {data?.source === 'sample' && <SampleDataBanner className="mb-6" />}

      <Panel>
        <div className="flex flex-col gap-4 border-b border-border p-4 sm:p-5">
          <div className="flex flex-col gap-3 md:flex-row">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
              <label htmlFor="case-search" className="sr-only">Search cases</label>
              <input
                id="case-search"
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search by case ID, customer, type or reason code"
                className="h-10 w-full rounded-lg border border-input bg-background pr-3 pl-9 text-sm outline-none placeholder:text-muted-foreground/70 focus-visible:border-primary focus-visible:ring-3 focus-visible:ring-primary/15"
              />
            </div>
            <label htmlFor="type-filter" className="sr-only">Request type</label>
            <select
              id="type-filter"
              value={requestType}
              onChange={(e) => setRequestType(e.target.value)}
              className="h-10 rounded-lg border border-input bg-background px-3 text-sm text-foreground outline-none focus-visible:border-primary focus-visible:ring-3 focus-visible:ring-primary/15 md:w-56"
            >
              <option value="ALL">All request types</option>
              {requestTypes.map((t) => (
                <option key={t} value={t}>{t}</option>
              ))}
            </select>
          </div>

          <div role="radiogroup" aria-label="Filter by decision" className="-mx-1 flex gap-1 overflow-x-auto px-1 pb-0.5">
            {FILTERS.map((f) => {
              const active = status === f
              return (
                <button
                  key={f}
                  type="button"
                  role="radio"
                  aria-checked={active}
                  onClick={() => setStatus(f)}
                  className={cn(
                    'flex h-8 shrink-0 items-center gap-1.5 rounded-lg px-3 text-[13px] font-medium transition-colors outline-none focus-visible:ring-3 focus-visible:ring-primary/20',
                    active ? 'bg-foreground text-background' : 'text-muted-foreground hover:bg-muted hover:text-foreground',
                  )}
                >
                  {f === 'ALL' ? 'All' : STATUS_LABEL[f]}
                  <span className={cn('rounded px-1 text-[11px] tabular-nums', active ? 'bg-background/20' : 'bg-muted')}>
                    {counts.get(f) ?? 0}
                  </span>
                </button>
              )
            })}
          </div>
        </div>

        {error ? (
          <ErrorState
            title="Could not load cases"
            message={error instanceof Error ? error.message : 'Unknown error'}
            action={<button type="button" onClick={() => mutate()} className={actionClasses('outline')}>Retry</button>}
          />
        ) : isLoading ? (
          <div className="flex flex-col gap-2 p-5" aria-busy="true" aria-label="Loading cases">
            {Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-11" />)}
          </div>
        ) : filtered.length === 0 ? (
          <EmptyState
            icon={SearchX}
            title={cases.length === 0 ? 'No cases yet' : 'No cases match your filters'}
            description={cases.length === 0 ? 'Submitted cases will appear here.' : 'Try a different search term or clear the filters.'}
            action={
              hasFilters ? (
                <button type="button" onClick={reset} className={actionClasses('outline')}>
                  <X aria-hidden="true" />
                  Clear filters
                </button>
              ) : undefined
            }
          />
        ) : (
          <>
            <CasesTable cases={filtered} caption="Case history" />
            <div className="flex items-center justify-between border-t border-border px-5 py-3 text-xs text-muted-foreground">
              <span aria-live="polite">
                Showing {filtered.length} of {cases.length} cases
              </span>
              {hasFilters && (
                <button type="button" onClick={reset} className="font-medium text-accent-foreground hover:underline">
                  Clear filters
                </button>
              )}
            </div>
          </>
        )}
      </Panel>
    </>
  )
}
