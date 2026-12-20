'use client'

import { ArrowLeft, FileQuestion, Printer } from 'lucide-react'
import { useCaseReport } from '@/hooks/use-cases'
import {
  EmptyState,
  ErrorState,
  PageHeader,
  Panel,
  SampleDataBanner,
  SampleTag,
  Skeleton,
} from '@/components/shared/primitives'
import { LinkButton, actionClasses } from '@/components/shared/link-button'
import { DecisionHero } from './decision-hero'
import {
  EvidenceTable,
  FactsVsClaims,
  HumanReviewCallout,
  Inconsistencies,
  MissingFields,
  StageSummary,
} from './report-sections'

export function ReportView({ caseId }: { caseId: string }) {
  const { data: report, error, isLoading, mutate } = useCaseReport(caseId)

  const back = (
    <LinkButton href="/cases" variant="ghost" className="-ml-2 h-8 px-2">
      <ArrowLeft aria-hidden="true" />
      Case history
    </LinkButton>
  )

  if (isLoading) {
    return (
      <div className="flex flex-col gap-6" aria-busy="true" aria-label="Loading report">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-48 rounded-xl" />
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-28 rounded-xl" />)}
        </div>
        <Skeleton className="h-64 rounded-xl" />
      </div>
    )
  }

  if (error) {
    return (
      <>
        <div className="mb-4">{back}</div>
        <Panel>
          <ErrorState
            title="Could not load decision report"
            message={error instanceof Error ? error.message : 'Unknown error'}
            action={<button type="button" onClick={() => mutate()} className={actionClasses('outline')}>Retry</button>}
          />
        </Panel>
      </>
    )
  }

  if (!report) {
    return (
      <>
        <div className="mb-4">{back}</div>
        <Panel>
          <EmptyState
            icon={FileQuestion}
            title={`No decision report for ${caseId}`}
            description="This case has no detailed report available in the current session."
            action={<LinkButton href="/cases" variant="outline">Back to case history</LinkButton>}
          />
        </Panel>
      </>
    )
  }

  return (
    <>
      <div className="mb-4">{back}</div>
      <PageHeader
        eyebrow={
          <span className="flex items-center gap-2">
            <span className="font-mono text-xs font-medium text-muted-foreground">{report.caseId}</span>
            {report.source === 'sample' && <SampleTag />}
          </span>
        }
        title={report.customerName || 'Decision report'}
        description={report.requestType}
        actions={
          <button type="button" onClick={() => window.print()} className={actionClasses('outline')}>
            <Printer aria-hidden="true" />
            Print report
          </button>
        }
      />

      {report.source === 'sample' && <SampleDataBanner className="mb-6" />}

      <div className="flex flex-col gap-6">
        {report.simulated && <div role="note" className="rounded-lg border border-warning/25 bg-warning/5 p-3 text-sm text-muted-foreground">
          <strong className="text-foreground">SIMULATED ONLY</strong> · No payment action was executed.
        </div>}
        <DecisionHero report={report} />
        {(report.mode === 'local_fixture' || report.mode === 'local_upload') && (
          <Panel className="p-5">
            <h2 className="text-sm font-semibold">Engine diagnostics</h2>
            <dl className="mt-3 grid gap-3 text-xs sm:grid-cols-2 lg:grid-cols-4">
              <div><dt className="text-muted-foreground">Simulated action</dt><dd className="mt-1 break-all font-mono">{report.simulatedAction}</dd></div>
              <div><dt className="text-muted-foreground">Days elapsed</dt><dd className="mt-1">{report.daysElapsed ?? 'Not determined'}</dd></div>
              <div><dt className="text-muted-foreground">Engine version</dt><dd className="mt-1">{report.engineVersion}</dd></div>
              <div><dt className="text-muted-foreground">Extraction</dt><dd className="mt-1">{report.llmProvider === 'gemini' ? (['ok', 'ok_after_retry'].includes(report.llmStatus ?? '') ? 'Gemini · live extraction' : 'Gemini · offline fallback') : 'Offline extraction'}</dd><dd className="mt-1 break-all text-muted-foreground">{report.llmModel} {report.llmStatus}</dd></div>
            </dl>
            <p className="mt-4 text-xs font-medium">Audit-only signals (not proof of fraud)</p>
            <div className="mt-2 flex flex-wrap gap-2">{report.deceptionFlags?.length ? report.deceptionFlags.map((flag) => <span key={flag} className="rounded bg-warning/10 px-2 py-1 font-mono text-xs text-warning">{flag}</span>) : <p className="text-xs text-muted-foreground">None reported</p>}</div>
            <details className="mt-4 text-xs"><summary className="cursor-pointer font-medium">Decision trace and audit hash</summary>
              <ol className="mt-3 space-y-1 font-mono text-muted-foreground">{report.decisionTrace?.map((t,i) => <li key={i} className="break-all">{t}</li>)}</ol>
              <p className="mt-3 break-all font-mono">{report.auditHash}</p>
            </details>
            <details className="mt-3 text-xs"><summary className="cursor-pointer font-medium">Raw engine JSON</summary>
              <pre className="mt-2 max-h-96 overflow-auto rounded-md bg-muted p-3">{JSON.stringify(report.engineResult,null,2)}</pre></details>
          </Panel>
        )}
        {report.mode === 'local_upload' && <Panel className="p-5">
          <h2 className="text-sm font-semibold">Approved source documents</h2>
          <p className="mt-2 text-xs text-muted-foreground">Bundle {report.bundleId} · exact SHA-256 match to operator-approved files. Simulation only.</p>
          <ul className="mt-3 space-y-3 text-xs">{report.sourceDocuments?.map((doc) => <li key={doc.sha256 + doc.category}>
            <p className="font-medium">{doc.filename} · {doc.category} · {doc.fileType.toUpperCase()}</p>
            <p className="break-all font-mono text-muted-foreground">SHA-256 {doc.sha256}</p>
          </li>)}</ul>
        </Panel>}
        <HumanReviewCallout review={report.humanReview} />
        <StageSummary stages={report.stages} />
        <Inconsistencies items={report.inconsistencies} />
        <MissingFields fields={report.missingFields} />
        <FactsVsClaims report={report} />
        <EvidenceTable evidence={report.evidence} />
        {report.customerMessage && (
          <Panel className="p-5">
            <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">Original customer message</p>
            <blockquote className="mt-3 border-l-2 border-warning/40 pl-4 text-sm leading-relaxed text-foreground">
              {report.customerMessage}
            </blockquote>
          </Panel>
        )}
      </div>
    </>
  )
}
