'use client'

import { Check, Circle, Loader2, RotateCcw, Sparkles } from 'lucide-react'
import { cn } from '@/lib/utils'
import { REQUIRED_CHECKS, type NewCaseField } from '@/lib/new-case'
import { Panel } from '@/components/shared/primitives'
import { actionClasses } from '@/components/shared/link-button'

export function AnalysisActions({
  missing,
  isValid,
  submitting,
  backendConnected,
  exceptionCount,
  submitError,
  onClear,
  onFocusField,
}: {
  missing: { field: NewCaseField; label: string }[]
  isValid: boolean
  submitting: boolean
  backendConnected: boolean
  exceptionCount: number
  submitError: string | null
  onClear: () => void
  onFocusField: (field: NewCaseField) => void
}) {
  const missingSet = new Set(missing.map((m) => m.field))
  const complete = REQUIRED_CHECKS.length - missing.length

  return (
    <Panel className="flex flex-col gap-5 p-5">
      <div>
        <div className="flex items-baseline justify-between">
          <h2 className="text-sm font-semibold text-foreground">Ready to analyze</h2>
          <span className="text-xs text-muted-foreground tabular-nums">
            {complete} of {REQUIRED_CHECKS.length} required
          </span>
        </div>
        <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-muted" aria-hidden="true">
          <div
            className="h-full rounded-full bg-primary transition-[width] duration-300"
            style={{ width: `${(complete / REQUIRED_CHECKS.length) * 100}%` }}
          />
        </div>
        <ul className="mt-4 flex flex-col gap-1">
          {REQUIRED_CHECKS.map(({ field, label }) => {
            const done = !missingSet.has(field)
            return (
              <li key={field}>
                <button
                  type="button"
                  onClick={() => onFocusField(field)}
                  className="flex w-full items-center gap-2.5 rounded-md px-1.5 py-1 text-left text-[13px] hover:bg-muted"
                >
                  {done ? (
                    <span className="flex size-4 items-center justify-center rounded-full bg-success text-success-foreground">
                      <Check className="size-2.5" strokeWidth={3} aria-hidden="true" />
                    </span>
                  ) : (
                    <Circle className="size-4 text-muted-foreground/50" aria-hidden="true" />
                  )}
                  <span className={cn(done ? 'text-muted-foreground line-through decoration-muted-foreground/40' : 'text-foreground')}>
                    {label}
                  </span>
                  <span className="sr-only">{done ? '— complete' : '— missing'}</span>
                </button>
              </li>
            )
          })}
          <li className="flex items-center gap-2.5 px-1.5 py-1 text-[13px]">
            <span
              className={cn('size-4 rounded-full border-2', exceptionCount > 0 ? 'border-success' : 'border-dashed border-warning')}
              aria-hidden="true"
            />
            <span className="text-muted-foreground">
              Exception register{' '}
              <span className={exceptionCount > 0 ? 'text-success' : 'text-warning'}>
                {exceptionCount > 0 ? 'provided' : 'missing'}
              </span>
            </span>
          </li>
        </ul>
      </div>

      {!backendConnected && (
        <p role="note" className="rounded-lg border border-warning/25 bg-warning/5 px-3.5 py-3 text-xs leading-relaxed text-muted-foreground">
          <span className="font-semibold text-foreground">Demo mode.</span> No analysis backend is connected, so submitting
          shows an integration preview. No decision will be generated.
        </p>
      )}

      <div className="flex flex-col gap-2">
        <button
          type="submit"
          disabled={!isValid || submitting}
          aria-describedby={!isValid ? 'analyze-blocked' : undefined}
          className={actionClasses('primary', 'h-11 w-full disabled:cursor-not-allowed disabled:opacity-50')}
        >
          {submitting ? (
            <>
              <Loader2 className="animate-spin" aria-hidden="true" />
              {backendConnected ? 'Submitting case…' : 'Preparing request…'}
            </>
          ) : (
            <>
              <Sparkles aria-hidden="true" />
              Analyze Request
            </>
          )}
        </button>
        <button type="button" onClick={onClear} disabled={submitting} className={actionClasses('outline', 'h-11 w-full')}>
          <RotateCcw aria-hidden="true" />
          Clear Form
        </button>
      </div>

      <div aria-live="polite" className="-mt-2 empty:hidden">
        {!isValid && (
          <p id="analyze-blocked" className="text-center text-xs text-muted-foreground">
            Complete {missing.length} required item{missing.length > 1 ? 's' : ''} to enable analysis.
          </p>
        )}
        {submitError && (
          <p role="alert" className="text-center text-xs text-destructive">{submitError}</p>
        )}
      </div>
    </Panel>
  )
}
