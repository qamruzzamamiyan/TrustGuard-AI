'use client'

import { ArrowRight, FilePlus2, Inbox } from 'lucide-react'
import { useCases } from '@/hooks/use-cases'
import {
  EmptyState,
  ErrorState,
  PageHeader,
  Panel,
  PanelHeader,
  SampleDataBanner,
  Skeleton,
  SystemStatus,
} from '@/components/shared/primitives'
import { isApiConfigured, isLocalEngineMode } from '@/lib/api/config'
import { LinkButton, actionClasses } from '@/components/shared/link-button'
import { CasesTable } from '@/components/shared/cases-table'
import { StatsGrid } from './stats-grid'
import { DecisionChart } from './decision-chart'
import { ActivityPanel } from './activity-panel'

export function OverviewView() {
  const { data, error, isLoading, mutate } = useCases()

  return (
    <>
      <PageHeader
        eyebrow={<SystemStatus connected={!error && !!data && isApiConfigured()} local={isLocalEngineMode()} />}
        title="Decision overview"
        description="Monitor customer requests and policy decisions."
        actions={
          <LinkButton href="/cases/new" variant="prominent" className="w-full sm:w-auto">
            <FilePlus2 aria-hidden="true" />
            New case
          </LinkButton>
        }
      />

      {isLocalEngineMode() && <div className="mb-6 rounded-xl border border-warning/25 bg-warning/5 p-4 text-sm text-muted-foreground"><strong className="text-foreground">Local simulation</strong> · Case results calculated by ExpoGen from fictional records. No payment actions.</div>}
      {data?.source === 'sample' && <SampleDataBanner className="mb-6" />}

      {error ? (
        <Panel>
          <ErrorState
            title="Could not load cases"
            message={error instanceof Error ? error.message : 'Unknown error'}
            action={
              <button type="button" onClick={() => mutate()} className={actionClasses('outline')}>
                Retry
              </button>
            }
          />
        </Panel>
      ) : isLoading || !data ? (
        <OverviewSkeleton />
      ) : (
        <div className="flex flex-col gap-6">
          <StatsGrid cases={data.cases} />

          <div className="grid gap-6 xl:grid-cols-3">
            <Panel className="min-w-0 overflow-hidden xl:col-span-2">
              <PanelHeader
                title="Recent cases"
                description="Latest requests evaluated against policy"
                action={
                  <LinkButton href="/cases" variant="ghost" className="h-8 px-2.5">
                    View all
                    <ArrowRight aria-hidden="true" />
                  </LinkButton>
                }
              />
              {data.cases.length === 0 ? (
                <EmptyState
                  icon={Inbox}
                  title="No cases yet"
                  description="Submit your first customer request to see a policy decision here."
                  action={<LinkButton href="/cases/new">Create a case</LinkButton>}
                />
              ) : (
                <CasesTable cases={data.cases.slice(0, 6)} caption="Recent cases" compact />
              )}
            </Panel>

            <div className="flex min-w-0 flex-col gap-6">
              <Panel>
                <PanelHeader title="Decision distribution" description="All decided cases" />
                <DecisionChart cases={data.cases} />
              </Panel>
            </div>
          </div>

          <Panel>
            <PanelHeader title="Recent activity" description="System and reviewer events" />
            <ActivityPanel items={data.activity} />
          </Panel>
        </div>
      )}
    </>
  )
}

function OverviewSkeleton() {
  return (
    <div className="flex flex-col gap-6" aria-busy="true" aria-label="Loading overview">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4 md:gap-4 xl:grid-cols-5">
        {Array.from({ length: 5 }).map((_, i) => (
          <Skeleton key={i} className={i === 0 ? 'col-span-2 h-40 rounded-xl md:col-span-4 xl:col-span-1' : 'h-40 rounded-xl'} />
        ))}
      </div>
      <div className="grid gap-6 xl:grid-cols-3">
        <Skeleton className="h-96 rounded-xl xl:col-span-2" />
        <Skeleton className="h-96 rounded-xl" />
      </div>
    </div>
  )
}
