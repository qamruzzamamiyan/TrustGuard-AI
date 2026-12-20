import type { Metadata } from 'next'
import { ReportView } from '@/components/report/report-view'

export const metadata: Metadata = { title: 'Decision Report' }

export default async function CaseReportPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params
  return <ReportView caseId={decodeURIComponent(id)} />
}
