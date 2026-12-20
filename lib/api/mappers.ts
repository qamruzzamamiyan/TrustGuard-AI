import { apiConfig } from './config'
import type {
  CaseStatus,
  CaseSummary,
  CustomerClaim,
  Decision,
  DecisionReport,
  Evidence,
  Inconsistency,
  SourceType,
  StageKey,
  VerificationStage,
  VerificationStatus,
} from '@/lib/types'

type Json = Record<string, unknown>

export class ResponseMappingError extends Error {
  constructor(message: string) {
    super(message)
    this.name = 'ResponseMappingError'
  }
}

export function getPath(obj: unknown, path: string): unknown {
  return path.split('.').reduce<unknown>((acc, key) => {
    if (acc && typeof acc === 'object') return (acc as Json)[key]
    return undefined
  }, obj)
}

const str = (v: unknown, fallback = '') => (typeof v === 'string' ? v : fallback)
const arr = (v: unknown): unknown[] => (Array.isArray(v) ? v : [])

export function normalizeDecision(value: unknown): Decision | null {
  if (typeof value !== 'string') return null
  const key = value.trim().toLowerCase() as keyof typeof apiConfig.decisionAliases
  if (apiConfig.decisionAliases[key]) return apiConfig.decisionAliases[key]
  const upper = value.trim().toUpperCase()
  if (['APPROVE', 'REJECT', 'REQUEST_INFO', 'ESCALATE'].includes(upper)) {
    return upper as Decision
  }
  return null
}

const SOURCE_TYPES: SourceType[] = ['policy', 'transaction', 'exception', 'customer_claim']
const STAGE_KEYS: StageKey[] = ['policy', 'transaction', 'claim', 'exception']
const STAGE_STATUSES: VerificationStatus[] = [
  'verified',
  'unverified',
  'contradicted',
  'not_provided',
  'error',
  'supported',
  'unsupported',
  'unverifiable',
  'not_required',
]

function mapEvidence(raw: unknown): Evidence | null {
  if (!raw || typeof raw !== 'object') return null
  const r = raw as Json
  const id = str(r.id)
  if (!id) return null
  const sourceType = str(r.sourceType ?? r.source_type) as SourceType
  return {
    id,
    sourceType: SOURCE_TYPES.includes(sourceType) ? sourceType : 'customer_claim',
    label: str(r.label ?? r.title, id),
    excerpt: str(r.excerpt) || undefined,
  }
}

function mapStage(raw: unknown): VerificationStage | null {
  if (!raw || typeof raw !== 'object') return null
  const r = raw as Json
  const key = str(r.key) as StageKey
  if (!STAGE_KEYS.includes(key)) return null
  const status = str(r.status) as VerificationStatus
  return {
    key,
    // Unknown statuses are treated as unverified, never as verified.
    status: STAGE_STATUSES.includes(status) ? status : 'unverified',
    summary: str(r.summary),
    evidenceIds: arr(r.evidenceIds).filter((x): x is string => typeof x === 'string'),
  }
}

function mapClaim(raw: unknown): CustomerClaim | null {
  if (!raw || typeof raw !== 'object') return null
  const r = raw as Json
  const statement = str(r.statement)
  if (!statement) return null
  const status = str(r.status)
  return {
    statement,
    status: status === 'verified' || status === 'contradicted' || status === 'supported' || status === 'unsupported' || status === 'unverifiable' ? status : 'unverified',
    evidenceIds: arr(r.evidenceIds).filter((x): x is string => typeof x === 'string'),
    note: str(r.note) || undefined,
    evidenceId: str(r.evidenceId) || undefined,
  }
}

function mapInconsistency(raw: unknown): Inconsistency | null {
  if (typeof raw === 'string') return { description: raw }
  if (!raw || typeof raw !== 'object') return null
  const r = raw as Json
  const description = str(r.description)
  if (!description) return null
  return {
    description,
    customerStatement: str(r.customerStatement) || undefined,
    recordStatement: str(r.recordStatement) || undefined,
    evidenceId: str(r.evidenceId) || undefined,
  }
}

const notNull = <T,>(v: T | null): v is T => v !== null

export function mapDecisionReport(
  raw: unknown,
  fallback: { caseId: string; customerName: string; customerMessage?: string },
): DecisionReport {
  const m = apiConfig.responseMapping
  const decision = normalizeDecision(getPath(raw, m.decision))
  if (!decision) {
    throw new ResponseMappingError(
      'The backend response did not include a recognised decision. No result has been shown.',
    )
  }
  if (['local_fixture', 'local_upload'].includes(str(getPath(raw, 'mode'))) && getPath(raw, 'simulated') !== true) throw new ResponseMappingError('Local response must be a simulation.')
  const review = getPath(raw, m.humanReview) as Json | undefined
  const confidence = getPath(raw, m.confidence)

  return {
    caseId: str(getPath(raw, m.caseId), fallback.caseId),
    customerName: str(getPath(raw, m.customerName), fallback.customerName),
    requestType: str(getPath(raw, m.requestType), 'Unclassified'),
    customerMessage: str(getPath(raw, 'customerMessage'), fallback.customerMessage),
    decision,
    reasonCode: str(getPath(raw, m.reasonCode), 'UNSPECIFIED'),
    explanation: str(getPath(raw, m.explanation)),
    confidence: typeof confidence === 'number' ? confidence : undefined,
    evidence: arr(getPath(raw, m.evidence)).map(mapEvidence).filter(notNull),
    missingFields: arr(getPath(raw, m.missingFields)).filter(
      (x): x is string => typeof x === 'string',
    ),
    inconsistencies: arr(getPath(raw, m.inconsistencies))
      .map(mapInconsistency)
      .filter(notNull),
    verifiedFacts: arr(getPath(raw, m.verifiedFacts))
      .map((f) =>
        typeof f === 'string'
          ? { statement: f }
          : f && typeof f === 'object'
            ? {
                statement: str((f as Json).statement),
                evidenceId: str((f as Json).evidenceId) || undefined,
              }
            : null,
      )
      .filter(notNull)
      .filter((f) => f.statement),
    customerClaims: arr(getPath(raw, m.customerClaims)).map(mapClaim).filter(notNull),
    humanReview: {
      recommended: Boolean(review?.recommended) || decision === 'ESCALATE',
      reason: str(review?.reason) || undefined,
    },
    stages: arr(getPath(raw, m.stages)).map(mapStage).filter(notNull),
    analyzedAt: str(getPath(raw, m.analyzedAt), new Date().toISOString()),
    source: 'api',
    simulated: getPath(raw, 'simulated') === true,
    mode: str(getPath(raw, 'mode')) || undefined,
    fixtureId: str(getPath(raw, 'fixtureId')) || undefined,
    simulatedAction: str(getPath(raw, 'simulatedAction')) || undefined,
    deceptionFlags: arr(getPath(raw, 'deceptionFlags')).filter((x): x is string => typeof x === 'string'),
    llmStatus: str(getPath(raw, 'llmStatus')) || undefined,
    llmProvider: str(getPath(raw, 'llmProvider')) || undefined,
    llmModel: str(getPath(raw, 'llmModel')) || undefined,
    bundleId: str(getPath(raw, 'bundleId')) || undefined,
    sourceDocuments: arr(getPath(raw, 'sourceDocuments')) as DecisionReport['sourceDocuments'],
    engineVersion: str(getPath(raw, 'engineVersion')) || undefined,
    auditHash: str(getPath(raw, 'auditHash')) || undefined,
    daysElapsed: typeof getPath(raw, 'daysElapsed') === 'number' ? getPath(raw, 'daysElapsed') as number : undefined,
    decisionTrace: arr(getPath(raw, 'decisionTrace')).filter((x): x is string => typeof x === 'string'),
    engineResult: getPath(raw, 'engineResult'),
  }
}

export function mapCaseSummary(raw: unknown): CaseSummary | null {
  if (!raw || typeof raw !== 'object') return null
  const r = raw as Json
  const id = str(r.id ?? r.caseId)
  if (!id) return null
  const status: CaseStatus = normalizeDecision(r.decision ?? r.status) ?? 'PENDING'
  return {
    id,
    customerName: str(r.customerName, 'Unknown'),
    requestType: str(r.requestType, 'Unclassified'),
    status,
    date: str(r.date ?? r.createdAt, new Date().toISOString()),
    reasonCode: str(r.reasonCode) || undefined,
  }
}
