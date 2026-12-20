export type Decision = 'APPROVE' | 'REJECT' | 'REQUEST_INFO' | 'ESCALATE'
export type CaseStatus = Decision | 'PENDING'

export type DataSource = 'api' | 'sample'

export type StageKey = 'policy' | 'transaction' | 'claim' | 'exception'

/**
 * verified      – confirmed against an official record
 * unverified    – could not be confirmed (no supporting record)
 * contradicted  – an official record conflicts with it
 * not_provided  – no source documents were supplied for this stage
 * error         – the backend failed to evaluate this stage
 */
export type VerificationStatus =
  | 'verified'
  | 'unverified'
  | 'contradicted'
  | 'not_provided'
  | 'error'
  | 'supported'
  | 'unsupported'
  | 'unverifiable'
  | 'not_required'

export type SourceType = 'policy' | 'transaction' | 'exception' | 'customer_claim'

export interface VerificationStage {
  key: StageKey
  status: VerificationStatus
  summary: string
  evidenceIds: string[]
}

export interface Evidence {
  id: string
  sourceType: SourceType
  label: string
  excerpt?: string
}

export interface VerifiedFact {
  statement: string
  evidenceId?: string
}

export interface CustomerClaim {
  evidenceIds?: string[]
  note?: string
  statement: string
  status: 'verified' | 'unverified' | 'contradicted' | 'supported' | 'unsupported' | 'unverifiable'
  evidenceId?: string
}

export interface Inconsistency {
  description: string
  customerStatement?: string
  recordStatement?: string
  evidenceId?: string
}

export interface HumanReview {
  recommended: boolean
  reason?: string
}

export interface DecisionReport {
  caseId: string
  customerName: string
  requestType: string
  customerMessage?: string
  decision: Decision
  reasonCode: string
  explanation: string
  confidence?: number
  evidence: Evidence[]
  missingFields: string[]
  inconsistencies: Inconsistency[]
  verifiedFacts: VerifiedFact[]
  customerClaims: CustomerClaim[]
  humanReview: HumanReview
  stages: VerificationStage[]
  analyzedAt: string
  source: DataSource
  simulated?: boolean
  mode?: string
  fixtureId?: string
  simulatedAction?: string
  deceptionFlags?: string[]
  llmStatus?: string
  llmProvider?: string
  llmModel?: string
  bundleId?: string
  sourceDocuments?: { filename: string; category: string; fileType: string; sha256: string; verification: string }[]
  engineVersion?: string
  auditHash?: string
  daysElapsed?: number
  decisionTrace?: string[]
  engineResult?: unknown
}

export interface CaseSummary {
  id: string
  customerName: string
  requestType: string
  status: CaseStatus
  date: string
  reasonCode?: string
}

export interface ActivityItem {
  id: string
  caseId: string
  kind: 'submitted' | 'decided' | 'escalated' | 'info_requested'
  message: string
  at: string
}

export interface DemoFixture {
  id: string
  label: string
  customerName: string
  customerMessage: string
  transactionId: string
}

export interface CaseDraft {
  fixtureId?: string
  caseId: string
  customerName: string
  requestType: string
  customerMessage: string
  policyFiles: File[]
  transactionFiles: File[]
  exceptionFiles: File[]
}

export interface CasesResult {
  cases: CaseSummary[]
  activity: ActivityItem[]
  source: DataSource
}
