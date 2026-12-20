import type { Decision } from '@/lib/types'

/** Default local fixture backend. Setting a public API URL opts into the team multipart API.
 * Static sample mode is explicit; network failures never substitute sample decisions. */
const externalUrl = (process.env.NEXT_PUBLIC_TRUSTGUARD_API_URL ?? '').replace(/\/$/, '')
export const integrationMode = process.env.NEXT_PUBLIC_TRUSTGUARD_MODE === 'sample' ? 'sample' : externalUrl ? 'external' : 'local'
export const isLocalEngineMode = () => integrationMode === 'local'

export const apiConfig = {
  baseUrl: externalUrl,
  timeoutMs: Number(process.env.NEXT_PUBLIC_TRUSTGUARD_API_TIMEOUT_MS ?? 90000),

  endpoints: {
    health: '/api/health',
    fixtures: '/api/fixtures',
    analyzeFixture: '/api/cases/analyze-fixture',
    analyze: '/api/cases/analyze',
    cases: '/api/cases',
    caseReport: (id: string) => `/api/cases/${encodeURIComponent(id)}/report`,
  },

  /** Multipart form field names sent to the analyze endpoint. */
  formFields: {
    caseId: 'caseId',
    customerName: 'customerName',
    requestType: 'requestType',
    customerMessage: 'customerMessage',
    policyFiles: 'policyDocuments',
    transactionFiles: 'transactionRecords',
    exceptionFiles: 'exceptionRegister',
  },

  /** Dot-paths into the backend JSON response for each DecisionReport field. */
  responseMapping: {
    caseId: 'caseId',
    customerName: 'customerName',
    requestType: 'requestType',
    decision: 'decision',
    reasonCode: 'reasonCode',
    explanation: 'explanation',
    confidence: 'confidence',
    evidence: 'evidence',
    missingFields: 'missingFields',
    inconsistencies: 'inconsistencies',
    verifiedFacts: 'verifiedFacts',
    customerClaims: 'customerClaims',
    humanReview: 'humanReview',
    stages: 'stages',
    analyzedAt: 'analyzedAt',
  },

  /** Dot-path to the array of cases in the list endpoint response. */
  casesListPath: 'cases',

  /** Normalises decision values returned by the backend. */
  decisionAliases: {
    approve: 'APPROVE',
    approved: 'APPROVE',
    reject: 'REJECT',
    rejected: 'REJECT',
    deny: 'REJECT',
    denied: 'REJECT',
    request_info: 'REQUEST_INFO',
    'request-info': 'REQUEST_INFO',
    'request info': 'REQUEST_INFO',
    needs_info: 'REQUEST_INFO',
    escalate: 'ESCALATE',
    escalated: 'ESCALATE',
  } satisfies Record<string, Decision>,
}

export function isApiConfigured() {
  return integrationMode !== 'sample'
}
