'use client'

import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts'
import { STATUS_LABEL } from '@/lib/format'
import type { CaseSummary, Decision } from '@/lib/types'

const SLICES: { key: Decision; color: string }[] = [
  { key: 'APPROVE', color: 'var(--chart-1)' },
  { key: 'REJECT', color: 'var(--chart-2)' },
  { key: 'REQUEST_INFO', color: 'var(--chart-3)' },
  { key: 'ESCALATE', color: 'var(--chart-4)' },
]

export function DecisionChart({ cases }: { cases: CaseSummary[] }) {
  const decided = cases.filter((c) => c.status !== 'PENDING')
  const pending = cases.length - decided.length
  const data = SLICES.map((s) => ({
    ...s,
    name: STATUS_LABEL[s.key],
    value: decided.filter((c) => c.status === s.key).length,
  }))
  const pct = (n: number) => (decided.length ? Math.round((n / decided.length) * 100) : 0)
  const summary = data.map((d) => `${d.name} ${d.value}`).join(', ')

  return (
    <div className="flex flex-col gap-6 p-5">
      <figure
        className="relative mx-auto size-52"
        aria-label={`${decided.length} decided cases: ${summary}`}
      >
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={data.filter((d) => d.value > 0)}
              dataKey="value"
              nameKey="name"
              innerRadius="72%"
              outerRadius="100%"
              paddingAngle={3}
              cornerRadius={6}
              startAngle={90}
              endAngle={-270}
              stroke="none"
              animationDuration={700}
            >
              {data
                .filter((d) => d.value > 0)
                .map((d) => (
                  <Cell key={d.key} fill={d.color} />
                ))}
            </Pie>
            <Tooltip
              formatter={(value) => [`${value} cases`, '']}
              separator=""
              contentStyle={{
                borderRadius: 10,
                border: '1px solid var(--border)',
                fontSize: 12,
                padding: '6px 10px',
                boxShadow: '0 8px 24px -12px rgb(16 23 42 / 0.25)',
              }}
            />
          </PieChart>
        </ResponsiveContainer>
        <figcaption className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-4xl font-semibold tracking-tight text-foreground tabular-nums">{decided.length}</span>
          <span className="mt-1 text-xs font-medium text-muted-foreground">decided cases</span>
        </figcaption>
      </figure>

      <ul className="flex flex-col gap-1">
        {data.map((d) => (
          <li
            key={d.key}
            className="flex items-center gap-3 rounded-lg px-2 py-2 text-[13px] transition-colors hover:bg-muted/60"
          >
            <span className="size-2.5 shrink-0 rounded-full" style={{ backgroundColor: d.color }} aria-hidden="true" />
            <span className="flex-1 text-foreground">{d.name}</span>
            <span className="text-muted-foreground tabular-nums">{pct(d.value)}%</span>
            <span className="w-6 text-right font-semibold text-foreground tabular-nums">{d.value}</span>
          </li>
        ))}
      </ul>

      <p className="flex items-center justify-between border-t border-border pt-4 text-xs text-muted-foreground tabular-nums">
        <span>Total cases</span>
        <span>
          <span className="font-semibold text-foreground">{cases.length}</span>
          {pending > 0 && ` · ${pending} pending`}
        </span>
      </p>
    </div>
  )
}
