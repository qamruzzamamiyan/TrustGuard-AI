import { apiConfig, isApiConfigured, isLocalEngineMode } from './config'
import { getPath, mapCaseSummary, mapDecisionReport } from './mappers'
import { mutate } from 'swr'
import { caseSession } from '@/lib/case-session'
import { SAMPLE_ACTIVITY, SAMPLE_CASES, SAMPLE_REPORTS } from '@/lib/sample-data'
import type { CaseDraft, CasesResult, DecisionReport, DemoFixture, ActivityItem } from '@/lib/types'

export class ApiNotConfiguredError extends Error {
  constructor() {
    super(
      'No analysis backend is configured. Set NEXT_PUBLIC_TRUSTGUARD_API_URL to connect the team service, or run the local backend.',
    )
    this.name = 'ApiNotConfiguredError'
  }
}

export class ApiRequestError extends Error {
  status?: number
  constructor(message: string, status?: number) {
    super(message)
    this.name = 'ApiRequestError'
    this.status = status
  }
}

async function request<T = unknown>(path: string, init?: RequestInit): Promise<T> {
  if (!isApiConfigured()) throw new ApiNotConfiguredError()

  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), apiConfig.timeoutMs)

  try {
    const res = await fetch(`${apiConfig.baseUrl}${path}`, {
      ...init,
      signal: init?.signal ?? controller.signal,
      headers: { Accept: 'application/json', ...init?.headers },
    })
    const body = await res.json().catch(() => null)
    if (!res.ok) {
      const message =
        (body && typeof body === 'object' && 'message' in body && String(body.message)) ||
        `Request failed with status ${res.status}`
      throw new ApiRequestError(message, res.status)
    }
    return body as T
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new ApiRequestError('The analysis service did not respond in time.')
    }
    if (err instanceof ApiRequestError) throw err
    throw new ApiRequestError('Could not reach the analysis service. Check the API URL and CORS settings.')
  } finally {
    clearTimeout(timer)
  }
}

export async function analyzeCase(draft: CaseDraft, signal?: AbortSignal): Promise<DecisionReport> {
  const f = apiConfig.formFields
  const form = new FormData()
  form.append(f.caseId, draft.caseId)
  form.append(f.customerName, draft.customerName)
  form.append(f.requestType, draft.requestType)
  form.append(f.customerMessage, draft.customerMessage)
  draft.policyFiles.forEach((file) => form.append(f.policyFiles, file))
  draft.transactionFiles.forEach((file) => form.append(f.transactionFiles, file))
  draft.exceptionFiles.forEach((file) => form.append(f.exceptionFiles, file))

  const raw = isLocalEngineMode() && draft.fixtureId
    ? await request(apiConfig.endpoints.analyzeFixture, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ caseId: draft.caseId, fixtureId: draft.fixtureId, customerName: draft.customerName, requestType: draft.requestType, customerMessage: draft.customerMessage }), signal })
    : await request(apiConfig.endpoints.analyze, { method: 'POST', body: form, signal })
  const report = mapDecisionReport(raw, {
    caseId: draft.caseId,
    customerName: draft.customerName,
    customerMessage: draft.customerMessage,
  })
  caseSession.saveReport(report)
  void mutate('cases')
  return report
}

export type SubmissionResult =
  | { mode: 'live'; caseId: string }
  | { mode: 'demo'; caseId: string; draft: CaseDraft; payloadFields: string[] }

/**
 * Entry point used by the New Case form. With a backend configured it stages
 * the draft so the Analysis page can run `analyzeCase`. Without one it returns
 * a demo result describing the request that would be sent — never a decision.
 */
export async function submitCaseForAnalysis(draft: CaseDraft): Promise<SubmissionResult> {
  caseSession.saveDraft(draft)
  if (isApiConfigured()) return { mode: 'live', caseId: draft.caseId }

  await new Promise((resolve) => setTimeout(resolve, 1200))
  const f = apiConfig.formFields
  const payloadFields = [f.caseId, f.customerName, f.requestType, f.customerMessage, f.policyFiles, f.transactionFiles]
  if (draft.exceptionFiles.length > 0) payloadFields.push(f.exceptionFiles)
  return { mode: 'demo', caseId: draft.caseId, draft, payloadFields }
}

export async function fetchCases(): Promise<CasesResult> {
  if (!isApiConfigured()) {
    return { cases: SAMPLE_CASES, activity: SAMPLE_ACTIVITY, source: 'sample' }
  }
  const raw = await request(apiConfig.endpoints.cases)
  const list = getPath(raw, apiConfig.casesListPath)
  const cases = (Array.isArray(list) ? list : [])
    .map(mapCaseSummary)
    .filter((c): c is NonNullable<typeof c> => c !== null)
  const activity = getPath(raw, 'activity')
  const derived: ActivityItem[] = isLocalEngineMode() ? cases.slice(0, 10).map((c) => ({
    id: c.id + '-decision', caseId: c.id,
    kind: c.status === 'ESCALATE' ? 'escalated' : c.status === 'REQUEST_INFO' ? 'info_requested' : c.status === 'PENDING' ? 'submitted' : 'decided',
    message: c.status === 'PENDING' ? 'Case submitted' : `Simulated ${c.status.toLowerCase().replace('_', ' ')} · ${c.reasonCode ?? ''}`,
    at: c.date,
  })) : []
  return { cases, activity: Array.isArray(activity) ? activity as ActivityItem[] : derived, source: 'api' }
}

export async function fetchCaseReport(id: string): Promise<DecisionReport | null> {
  const local = caseSession.getReport(id)
  if (local) return local
  if (!isApiConfigured()) return SAMPLE_REPORTS[id] ?? null
  const draft = caseSession.getDraft(id)
  const raw = await request(apiConfig.endpoints.caseReport(id))
  return mapDecisionReport(raw, {
    caseId: id,
    customerName: draft?.customerName ?? '',
    customerMessage: draft?.customerMessage,
  })
}

export async function checkHealth(): Promise<{ ok: boolean; latencyMs: number }> {
  const start = performance.now()
  await request(apiConfig.endpoints.health)
  return { ok: true, latencyMs: Math.round(performance.now() - start) }
}

export function getSampleReport(id: string) {
  return SAMPLE_REPORTS[id] ?? null
}

export async function fetchFixtures(): Promise<DemoFixture[]> {
  const raw = await request<{ fixtures: DemoFixture[] }>(apiConfig.endpoints.fixtures)
  return raw.fixtures
}
