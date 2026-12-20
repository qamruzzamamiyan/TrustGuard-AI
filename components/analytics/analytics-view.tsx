'use client'

import { useMemo } from 'react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { BarChart3 } from 'lucide-react'
import { useCases } from '@/hooks/use-cases'
import {
  EmptyState,
  ErrorState,
  PageHeader,
  Panel,
  PanelHeader,
  SampleDataBanner,
  Skeleton,
} from '@/components/shared/primitives'
import { actionClasses } from '@/components/shared/link-button'
import { DecisionChart } from '@/components/overview/decision-chart'
import { formatDate } from '@/lib/format'

const tooltipStyle = {
  borderRadius: 8,
  border: '1px solid var(--border)',
  fontSize: 12,
  boxShadow: '0 8px 24px -12px rgb(16 23 42 / 0.2)',
}

export function AnalyticsView() {
  const { data, error, isLoading, mutate } = useCases()
  const cases = data?.cases ?? []

  const byDay = useMemo(() => {
    const map = new Map<string, { day: string; APPROVE: number; REJECT: number; REQUEST_INFO: number; ESCALATE: number }>()
    ;[...cases].reverse().forEach((c) => {
      const day = formatDate(c.date).replace(/, \d{4}$/, '')
      const row = map.get(day) ?? { day, APPROVE: 0, REJECT: 0, REQUEST_INFO: 0, ESCALATE: 0 }
      if (c.status !== 'PENDING') row[c.status] += 1
      map.set(day, row)
    })
    return Array.from(map.values())
  }, [cases])

  const reasons = useMemo(() => {
    const map = new Map<string, number>()
    cases.forEach((c) => c.reasonCode && map.set(c.reasonCode, (map.get(c.reasonCode) ?? 0) + 1))
    return Array.from(map.entries())
      .map(([code, count]) => ({ code, count }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 6)
  }, [cases])

  return (
    <>
      <PageHeader title="Analytics" description="Decision volume and the reasons driving outcomes." />
      {data?.source === 'sample' && <SampleDataBanner className="mb-6" />}

      {error ? (
        <Panel>
          <ErrorState
            title="Could not load analytics"
            message={error instanceof Error ? error.message : 'Unknown error'}
            action={<button type="button" onClick={() => mutate()} className={actionClasses('outline')}>Retry</button>}
          />
        </Panel>
      ) : isLoading ? (
        <div className="grid gap-6 xl:grid-cols-3">
          <Skeleton className="h-96 rounded-xl xl:col-span-2" />
          <Skeleton className="h-96 rounded-xl" />
        </div>
      ) : cases.length === 0 ? (
        <Panel>
          <EmptyState icon={BarChart3} title="No data yet" description="Analytics appear once cases have been decided." />
        </Panel>
      ) : (
        <div className="flex flex-col gap-6">
          <div className="grid gap-6 xl:grid-cols-3">
            <Panel className="xl:col-span-2">
              <PanelHeader title="Decisions by day" description="Stacked by outcome" />
              <div className="h-80 p-5">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={byDay} margin={{ left: -20, right: 8 }}>
                    <CartesianGrid vertical={false} stroke="var(--border)" />
                    <XAxis dataKey="day" tickLine={false} axisLine={false} fontSize={12} stroke="var(--muted-foreground)" />
                    <YAxis allowDecimals={false} tickLine={false} axisLine={false} fontSize={12} stroke="var(--muted-foreground)" />
                    <Tooltip contentStyle={tooltipStyle} cursor={{ fill: 'var(--muted)' }} />
                    <Bar dataKey="APPROVE" name="Approve" stackId="a" fill="var(--chart-1)" />
                    <Bar dataKey="REJECT" name="Reject" stackId="a" fill="var(--chart-2)" />
                    <Bar dataKey="REQUEST_INFO" name="Request info" stackId="a" fill="var(--chart-3)" />
                    <Bar dataKey="ESCALATE" name="Escalate" stackId="a" fill="var(--chart-4)" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Panel>
            <Panel>
              <PanelHeader title="Outcome mix" description="All decided cases" />
              <DecisionChart cases={cases} />
            </Panel>
          </div>

          <Panel>
            <PanelHeader title="Top reason codes" description="Most frequent decision drivers" />
            <ul className="flex flex-col gap-3 p-5">
              {reasons.map((r) => {
                const max = reasons[0]?.count ?? 1
                return (
                  <li key={r.code} className="grid grid-cols-[8rem_1fr_2rem] items-center gap-3 text-[13px] sm:grid-cols-[10rem_1fr_2rem]">
                    <span className="truncate font-mono text-foreground">{r.code}</span>
                    <span className="h-2 overflow-hidden rounded-full bg-muted">
                      <span className="block h-full rounded-full bg-primary" style={{ width: `${(r.count / max) * 100}%` }} />
                    </span>
                    <span className="text-right font-medium text-foreground tabular-nums">{r.count}</span>
                  </li>
                )
              })}
            </ul>
          </Panel>
        </div>
      )}
    </>
  )
}
