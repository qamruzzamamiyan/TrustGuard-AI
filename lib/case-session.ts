import type { CaseDraft, DecisionReport } from '@/lib/types'

// In-memory, tab-scoped hand-off between the New Case, Analysis and Report
// pages. Uploaded File objects cannot be serialised, so they stay in memory.
const drafts = new Map<string, CaseDraft>()
const reports = new Map<string, DecisionReport>()

export const caseSession = {
  saveDraft(draft: CaseDraft) {
    drafts.set(draft.caseId, draft)
  },
  getDraft(id: string) {
    return drafts.get(id)
  },
  saveReport(report: DecisionReport) {
    reports.set(report.caseId, report)
  },
  getReport(id: string) {
    return reports.get(id)
  },
}
