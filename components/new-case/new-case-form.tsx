'use client'

import { useState } from 'react'
import useSWR from 'swr'
import { fetchFixtures } from '@/lib/api/client'
import { generateCaseId, REQUEST_TYPES } from '@/lib/new-case'
import { useRouter } from 'next/navigation'
import { BookOpenCheck, Loader2, Receipt, ScrollText, Sparkles, Wand2 } from 'lucide-react'
import { cn } from '@/lib/utils'
import { caseSession } from '@/lib/case-session'
import { isApiConfigured, isLocalEngineMode } from '@/lib/api/config'
import { Panel, PanelHeader } from '@/components/shared/primitives'
import { actionClasses } from '@/components/shared/link-button'
import { FileDropZone } from './file-drop-zone'

interface FormState {
  caseId: string
  fixtureId: string
  sourceMode: "fixture" | "upload"
  requestType: string
  customerName: string
  customerMessage: string
  policyFiles: File[]
  transactionFiles: File[]
  exceptionFiles: File[]
}

type Errors = Partial<Record<keyof FormState, string>>

const EMPTY: FormState = {
  caseId: '',
  fixtureId: '',
  sourceMode: 'fixture',
  requestType: 'Refund',
  customerName: '',
  customerMessage: '',
  policyFiles: [],
  transactionFiles: [],
  exceptionFiles: [],
}

const MESSAGE_MAX = 5000

function validate(v: FormState): Errors {
  const e: Errors = {}
  if (v.caseId.trim() && !/^[A-Za-z0-9_-]{3,32}$/.test(v.caseId.trim()))
    e.caseId = 'Use 3–32 letters, numbers, dashes or underscores.'
  if (v.customerName.trim().length < 2) e.customerName = 'Enter the customer’s full name.'
  else if (v.customerName.length > 120) e.customerName = 'Name must be under 120 characters.'
  if (v.customerMessage.trim().length < 20)
    e.customerMessage = 'Paste the full customer message (at least 20 characters).'
  else if (v.customerMessage.length > MESSAGE_MAX) e.customerMessage = `Maximum ${MESSAGE_MAX} characters.`
  if (isLocalEngineMode() && v.sourceMode === "fixture" && !v.fixtureId) e.fixtureId = 'Select a trusted fictional record set.'
  if ((!isLocalEngineMode() || v.sourceMode === "upload") && v.policyFiles.length === 0) e.policyFiles = 'At least one policy document is required to verify the request.'
  if ((!isLocalEngineMode() || v.sourceMode === "upload") && !v.transactionFiles.length) e.transactionFiles = 'Upload a transaction record.'
  if ([...v.policyFiles, ...v.transactionFiles, ...v.exceptionFiles].reduce((n, f) => n + f.size, 0) > 3 * 1024 * 1024)
    e.policyFiles = 'All files together must be under 3 MB.'
  return e
}

export function NewCaseForm() {
  const router = useRouter()
  const local = isLocalEngineMode()
  const { data: fixtures, error: fixtureError, isLoading: fixturesLoading, mutate: reloadFixtures } = useSWR(local ? 'fixtures' : null, fetchFixtures, { revalidateOnFocus: false })
  const [values, setValues] = useState<FormState>(EMPTY)
  const fixtureMode = local && values.sourceMode === "fixture"
  const [errors, setErrors] = useState<Errors>({})
  const [submitting, setSubmitting] = useState(false)
  const [attempted, setAttempted] = useState(false)

  const update = <K extends keyof FormState>(key: K, value: FormState[K]) => {
    const next = { ...values, [key]: value }
    setValues(next)
    if (attempted) setErrors(validate(next))
  }

  const onSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    setAttempted(true)
    const found = validate(values)
    setErrors(found)
    if (Object.keys(found).length > 0) {
      const first = Object.keys(found)[0]
      document.querySelector<HTMLElement>(`[data-field="${first}"] input, [data-field="${first}"] textarea, [data-field="${first}"] select`)?.focus()
      return
    }
    setSubmitting(true)
    const caseId = values.caseId.trim() || generateCaseId()
    caseSession.saveDraft({ ...values, fixtureId: fixtureMode ? values.fixtureId : undefined, caseId, customerName: values.customerName.trim() })
    router.push(`/cases/${encodeURIComponent(caseId)}/analysis`)
  }

  const generateId = () => update('caseId', generateCaseId())
  const chooseFixture = (id: string) => {
    const f = fixtures?.find((item) => item.id === id)
    const next = { ...values, fixtureId: id, ...(f ? { customerName: f.customerName, customerMessage: f.customerMessage, requestType: 'Refund' } : {}) }
    setValues(next)
    if (attempted) setErrors(validate(next))
  }

  return (
    <form onSubmit={onSubmit} noValidate className="grid gap-6 xl:grid-cols-5">
      <div className="flex flex-col gap-6 xl:col-span-3">
        <Panel>
          <PanelHeader title="Case details" description="Identify the case and enter the customer’s request." />
          <div className="grid gap-5 p-5 sm:grid-cols-2">
            <Field id="caseId" label="Case ID" error={errors.caseId} required={false}>
              <div className="relative">
                <input
                  id="caseId"
                  value={values.caseId}
                  onChange={(e) => update('caseId', e.target.value)}
                  placeholder="Auto-generated if blank"
                  autoComplete="off"
                  aria-invalid={Boolean(errors.caseId)}
                  aria-describedby={errors.caseId ? 'caseId-error' : undefined}
                  className={inputClass(errors.caseId, 'pr-10 font-mono')}
                />
                <button
                  type="button"
                  onClick={generateId}
                  className="absolute top-1/2 right-1.5 flex size-7 -translate-y-1/2 items-center justify-center rounded-md text-muted-foreground hover:bg-muted hover:text-foreground"
                  aria-label="Generate case ID"
                  title="Generate case ID"
                >
                  <Wand2 className="size-3.5" aria-hidden="true" />
                </button>
              </div>
            </Field>

            <Field id="customerName" label="Customer name" error={errors.customerName}>
              <input
                id="customerName"
                value={values.customerName}
                onChange={(e) => update('customerName', e.target.value)}
                placeholder="Jordan Ellis"
                autoComplete="off"
                aria-invalid={Boolean(errors.customerName)}
                aria-describedby={errors.customerName ? 'customerName-error' : undefined}
                className={inputClass(errors.customerName)}
              />
            </Field>

            {local && <div className="sm:col-span-2">
              <Field id="sourceMode" label="Source mode">
                <select id="sourceMode" value={values.sourceMode} onChange={(e) => {
                  setValues({ ...values, sourceMode: e.target.value as FormState["sourceMode"], fixtureId: '', requestType: 'Refund', policyFiles: [], transactionFiles: [], exceptionFiles: [] })
                  setErrors({})
                }} className={inputClass()}>
                  <option value="fixture">Built-in demo scenario</option>
                  <option value="upload">Approved document upload</option>
                </select>
              </Field>
            </div>}
            <div className="sm:col-span-2">
              {fixtureMode ? (
                <Field id="fixtureId" label="Trusted fictional record set" error={errors.fixtureId}>
                  <select id="fixtureId" value={values.fixtureId} onChange={(e) => chooseFixture(e.target.value)}
                    disabled={fixturesLoading || Boolean(fixtureError)} className={inputClass(errors.fixtureId)}>
                    <option value="">{fixturesLoading ? 'Loading record sets…' : 'Select a scenario'}</option>
                    {fixtures?.map((f) => <option key={f.id} value={f.id}>{f.id} · {f.label}</option>)}
                  </select>
                  {fixtureError && <div role="alert" className="text-xs text-destructive">Local engine is unavailable. Start the Python backend. <button type="button" onClick={() => reloadFixtures()} className="underline">Retry</button></div>}
                  <p className="text-xs text-muted-foreground">Selecting a scenario loads its message and server-owned records. Edit the message to test persuasion; the trusted facts stay unchanged.</p>
                </Field>
              ) : (
                <Field id="requestType" label="Request type">
                  <select id="requestType" value={values.requestType} onChange={(e) => update('requestType',e.target.value)} className={inputClass()}>
                    {(local ? ["Refund"] : REQUEST_TYPES).map((t) => <option key={t}>{t}</option>)}
                  </select>
                </Field>
              )}
            </div>
            <div className="sm:col-span-2">
              <Field
                id="customerMessage"
                required
                label="Customer message"
                error={errors.customerMessage}
                hint={`${values.customerMessage.length.toLocaleString()} / ${MESSAGE_MAX.toLocaleString()}`}
              >
                <textarea
                  id="customerMessage"
                  value={values.customerMessage}
                  onChange={(e) => update('customerMessage', e.target.value)}
                  rows={8}
                  placeholder="Paste the full message exactly as the customer sent it. Statements in this message are treated as unverified claims."
                  aria-invalid={Boolean(errors.customerMessage)}
                  aria-describedby={errors.customerMessage ? 'customerMessage-error' : undefined}
                  className={inputClass(errors.customerMessage, 'h-auto min-h-40 resize-y py-2.5 leading-relaxed')}
                />
              </Field>
            </div>
          </div>
        </Panel>

        {fixtureMode ? (
          <Panel>
            <PanelHeader title="Trusted sources" description="Local simulation · refund policy only" />
            <div className="flex flex-col gap-3 p-5 text-sm">
              <p className="text-muted-foreground">Policy, transaction and exception records are retrieved from ExpoGen’s server-controlled fictional fixtures. Use Approved document upload to submit an exact operator-approved bundle. Use fictional messages only: when Gemini is enabled, message text is sent to Google for claim extraction.</p>
              <p className="font-mono text-xs text-muted-foreground">{values.fixtureId ? `Selected: ${values.fixtureId} · ${fixtures?.find((f) => f.id === values.fixtureId)?.transactionId ?? ''}` : 'Select a record set above.'}</p>
            </div>
          </Panel>
        ) : (
        <Panel>
          <PanelHeader title="Source documents" description="Upload PDF, TXT or JSON, up to 3 MB combined. Submit every exact file in one approved bundle." />
          <div className="flex flex-col gap-6 p-5">
            {local && <p className="text-xs text-muted-foreground">Use the supplied demo_uploads folders. Unapproved, altered or incomplete bundles are blocked. Uploads must contain the structured record format; arbitrary prose and scanned PDFs require operator review.</p>}
            <div data-field="policyFiles">
              <FileDropZone
                label="Policy documents"
                description="Refund, warranty, delivery or goodwill policies"
                icon={BookOpenCheck}
                files={values.policyFiles}
                onChange={(f) => update('policyFiles', f)}
                required
                error={errors.policyFiles}
              />
            </div>
            <FileDropZone
              label="Transaction records"
              description="Orders, payments, shipping and delivery logs"
              icon={Receipt}
              files={values.transactionFiles}
              onChange={(f) => update('transactionFiles', f)}
              required
              error={errors.transactionFiles}
            />
            <FileDropZone
              label="Exception register"
              description="Pre-approved exceptions, credits and overrides"
              icon={ScrollText}
              files={values.exceptionFiles}
              onChange={(f) => update('exceptionFiles', f)}
            />
          </div>
        </Panel>
        )}
      </div>

      <aside className="xl:col-span-2">
        <div className="flex flex-col gap-4 xl:sticky xl:top-10">
          <Panel className="p-5">
            <h2 className="text-sm font-semibold text-foreground">How verification works</h2>
            <ol className="mt-4 flex flex-col gap-4">
              {[
                ['Policy verification', 'Matches the request to the applicable policy clause.'],
                ['Transaction verification', 'Confirms orders, payments and delivery against records.'],
                ['Customer claim verification', 'Each customer statement is checked; anything without a record stays unverified.'],
                ['Exception verification', 'Checks the exception register for approved overrides.'],
              ].map(([title, body], i) => (
                <li key={title} className="flex gap-3">
                  <span className="flex size-6 shrink-0 items-center justify-center rounded-full bg-accent text-xs font-semibold text-accent-foreground">
                    {i + 1}
                  </span>
                  <div>
                    <p className="text-[13px] font-medium text-foreground">{title}</p>
                    <p className="mt-0.5 text-[13px] leading-relaxed text-muted-foreground">{body}</p>
                  </div>
                </li>
              ))}
            </ol>
          </Panel>

          {local && (
            <div role="note" className="rounded-xl border border-warning/25 bg-warning/5 p-4 text-[13px] leading-relaxed text-muted-foreground">
              <span className="font-semibold text-foreground">Simulation only.</span> Real decisions are calculated by the local Python rules from fictional records. No refund is executed. If Gemini is enabled, only the synthetic customer message is sent to it.
            </div>
          )}
          {!isApiConfigured() && (
            <div role="note" className="rounded-xl border border-warning/25 bg-warning/5 p-4 text-[13px] leading-relaxed text-muted-foreground">
              <span className="font-semibold text-foreground">No backend connected.</span> You can submit the form, but analysis will report that the service is unavailable — no decision will be generated.
            </div>
          )}

          <div className="flex flex-col gap-2 sm:flex-row xl:flex-col">
            <button type="submit" disabled={submitting || (fixtureMode && (fixturesLoading || Boolean(fixtureError)))} className={actionClasses('primary', 'h-11 w-full')}>
              {submitting ? (
                <>
                  <Loader2 className="animate-spin" aria-hidden="true" />
                  Preparing analysis…
                </>
              ) : (
                <>
                  <Sparkles aria-hidden="true" />
                  Analyze request
                </>
              )}
            </button>
            <button
              type="button"
              onClick={() => {
                setValues(EMPTY)
                setErrors({})
                setAttempted(false)
              }}
              disabled={submitting}
              className={actionClasses('ghost', 'h-11 w-full')}
            >
              Clear form
            </button>
          </div>
          {attempted && Object.keys(errors).length > 0 && (
            <p role="alert" className="text-center text-xs text-destructive">
              Please fix {Object.keys(errors).length} field{Object.keys(errors).length > 1 ? 's' : ''} before analyzing.
            </p>
          )}
        </div>
      </aside>
    </form>
  )
}

function inputClass(error?: string, extra?: string) {
  return cn(
    'h-10 w-full rounded-lg border bg-card px-3 text-sm text-foreground shadow-card outline-none transition-colors placeholder:text-muted-foreground/70 focus-visible:ring-3',
    error
      ? 'border-destructive/60 focus-visible:ring-destructive/15'
      : 'border-input focus-visible:border-primary focus-visible:ring-primary/15',
    extra,
  )
}

function Field({
  id,
  label,
  error,
  hint,
  required = true,
  children,
}: {
  id: string
  label: string
  error?: string
  hint?: string
  required?: boolean
  children: React.ReactNode
}) {
  return (
    <div data-field={id} className="flex flex-col gap-1.5">
      <div className="flex items-baseline justify-between">
        <label htmlFor={id} className="text-sm font-medium text-foreground">
          {label}
          {required && <span className="ml-0.5 text-destructive" aria-hidden="true">*</span>}
        </label>
        {hint && <span className="text-xs text-muted-foreground tabular-nums">{hint}</span>}
      </div>
      {children}
      {error && (
        <p id={`${id}-error`} className="text-xs text-destructive">{error}</p>
      )}
    </div>
  )
}
