import type { Metadata } from 'next'
import { HistoryView } from '@/components/history/history-view'

export const metadata: Metadata = { title: 'Case History' }

export default function CaseHistoryPage() {
  return <HistoryView />
}
