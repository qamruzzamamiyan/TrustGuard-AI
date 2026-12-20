'use client'

import useSWR from 'swr'
import { motion } from 'framer-motion'
import { ArrowRight, FileSearch, Loader2, PlugZap, RotateCcw } from 'lucide-react'
import { cn } from '@/lib/utils'
import { caseSession } from '@/lib/case-session'
import { analyzeCase, ApiNotConfiguredError } from '@/lib/api/client'
import { EmptyState, ErrorState, PageHeader, Panel, PanelHeader } from '@/components/shared/primitives'
import { LinkButton, actionClasses } from '@/components/shared/link-button'
import { DecisionBadge } from '@/components/shared/primitives'
import { STAGES, VerificationBadge } from '@/components/shared/verification'
import type { DecisionReport, VerificationStage } from '@/lib/types'

export function AnalysisView({ caseId }: { caseId: string }) {
  const draft = caseSession.getDraft(caseId)
  const { data, error, isLoading, mutate } = useSWR<DecisionReport>(
    draft ? ['analyze', caseId] : null,
    () => analyzeCase(draft!),
    {
      revalidateOnFocus: false,
      revalidateIfStale: false,
      revalidateOnReconnect: false,
      shouldRetryOnError: false,
    },
  )

  if (!draft) {
    return (
      <>
        <PageHeader title="Analysis" description={`Case ${caseId}`} />
        <Panel>
          <EmptyState
            icon={FileSearch}
            title="No submission found for this case"
            description="Analysis runs on a case submitted in this session. Uploaded files are kept in memory only, so start a new submission to analyze it."
            action={<LinkButton href="/cases/new">Start a new case</LinkButton>}
          />
        </Panel>
      </>
    )
  }

  const notConfigured = error instanceof ApiNotConfiguredError
  const phase: 'running' | 'error' | 'done' = isLoading ? 'running' : error ? 'error' : 'done'
  const stageResult = (key: VerificationStage['key']) => data?.stages.find((s) => s.key === key)
  const docCount = draft.policyFiles.length + draft.transactionFiles.length + draft.exceptionFiles.length

  return (
    <>
      <PageHeader
        eyebrow={<span className="font-mono text-xs font-medium text-muted-foreground">{caseId}</span>}
        title={phase === 'running' ? 'Analyzing request…' : phase === 'error' ? 'Analysis could not complete' : 'Analysis complete'}
        description={draft.fixtureId ? `${draft.customerName} · Fictional source set ${draft.fixtureId} · simulation only` : `${draft.customerName} · ${docCount} source document${docCount === 1 ? '' : 's'} submitted`}
      />

      <div className="grid gap-6 xl:grid-cols-3">
        <Panel className="xl:col-span-2">
          <PanelHeader
            title="Verification pipeline"
            description="Each stage is reported exactly as returned by the analysis service."
          />
          {phase === 'running' && (
            <div className="h-0.5 overflow-hidden bg-muted" role="progressbar" aria-label="Analysis in progress">
              <motion.div
                className="h-full w-1/3 bg-primary"
                animate={{ x: ['-100%', '300%'] }}
                transition={{ duration: 1.4, repeat: Infinity, ease: 'easeInOut' }}
              />
            </div>
          )}
          <ol className="flex flex-col">
            {STAGES.map((stage, i) => {
              const result = stageResult(stage.key)
              return (
                <motion.li
                  key={stage.key}
                  initial={{ opacity: 0, x: -6 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: i * 0.08 }}
                  className="flex gap-4 border-b border-border px-5 py-4 last:border-0"
                >
                  <span
                    className={cn(
                      'flex size-10 shrink-0 items-center justify-center rounded-xl ring-1 ring-inset',
                      phase === 'done' && result
                        ? 'bg-card text-foreground ring-border'
                        : phase === 'error'
                          ? 'bg-muted text-muted-foreground ring-border'
                          : 'bg-accent text-primary ring-primary/15',
                    )}
                  >
                    <stage.icon className="size-4.5" aria-hidden="true" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-sm font-medium text-foreground">{stage.label}</p>
                      <StageStatus phase={phase} result={result} />
                    </div>
                    <p className="mt-0.5 text-[13px] leading-relaxed text-muted-foreground">
                      {phase === 'done' && result ? result.summary : stage.description}
                    </p>
                    {phase === 'done' && result && result.evidenceIds.length > 0 && (
                      <p className="mt-2 flex flex-wrap gap-1.5">
                        {result.evidenceIds.map((id) => (
                          <span key={id} className="rounded bg-muted px-1.5 py-0.5 font-mono text-[11px] text-muted-foreground">
                            {id}
                          </span>
                        ))}
                      </p>
                    )}
                  </div>
                </motion.li>
              )
            })}
          </ol>
        </Panel>

        <div className="flex flex-col gap-6">
          {phase === 'running' && (
            <Panel className="p-5">
              <div className="flex items-center gap-3">
                <Loader2 className="size-5 animate-spin text-primary" aria-hidden="true" />
                <p className="text-sm font-medium text-foreground">Waiting for analysis service</p>
              </div>
              <p className="mt-2 text-[13px] leading-relaxed text-muted-foreground">
                Stage results are shown only once the service returns them. Nothing is marked verified in the meantime.
              </p>
            </Panel>
          )}

          {phase === 'error' && (
            <Panel>
              {notConfigured ? (
                <ErrorState
                  title="Analysis service not connected"
                  message="No backend URL is configured, so no decision was generated. TrustGuard never substitutes sample results for a real analysis."
                  action={
                    <LinkButton href="/settings" variant="outline">
                      <PlugZap aria-hidden="true" />
                      Configure API
                    </LinkButton>
                  }
                />
              ) : (
                <ErrorState
                  title="Analysis failed"
                  message={error instanceof Error ? error.message : 'Unknown error'}
                  action={
                    <button type="button" onClick={() => mutate()} className={actionClasses('outline')}>
                      <RotateCcw aria-hidden="true" />
                      Retry analysis
                    </button>
                  }
                />
              )}
            </Panel>
          )}

          {phase === 'done' && data && (
            <Panel className="p-5">
              <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">{data.simulated ? 'Simulated decision' : 'Decision'}</p>
              <div className="mt-2 flex items-center gap-2">
                <DecisionBadge status={data.decision} className="px-2.5 py-1 text-sm" />
                <span className="font-mono text-xs text-muted-foreground">{data.reasonCode}</span>
              </div>
              <p className="mt-3 text-[13px] leading-relaxed text-muted-foreground line-clamp-4">{data.explanation}</p>
              <LinkButton href={`/cases/${encodeURIComponent(caseId)}`} className="mt-5 w-full">
                View decision report
                <ArrowRight aria-hidden="true" />
              </LinkButton>
            </Panel>
          )}

          <Panel className="p-5">
            <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">Customer message</p>
            <p className="mt-1 text-[11px] text-warning">Unverified claim until matched to a record</p>
            <blockquote className="mt-3 border-l-2 border-warning/40 pl-3 text-[13px] leading-relaxed text-foreground line-clamp-6">
              {draft.customerMessage}
            </blockquote>
          </Panel>
        </div>
      </div>
    </>
  )
}

function StageStatus({ phase, result }: { phase: 'running' | 'error' | 'done'; result?: VerificationStage }) {
  if (phase === 'running') {
    return (
      <span className="inline-flex items-center gap-1.5 text-xs font-medium text-accent-foreground">
        <Loader2 className="size-3 animate-spin" aria-hidden="true" />
        Checking
      </span>
    )
  }
  if (phase === 'error') return <span className="text-xs font-medium text-muted-foreground">Not run</span>
  if (!result) return <span className="text-xs font-medium text-muted-foreground">Not reported</span>
  return <VerificationBadge status={result.status} />
}
