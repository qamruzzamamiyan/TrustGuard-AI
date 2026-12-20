'use client'

import useSWR from 'swr'
import { fetchCaseReport, fetchCases } from '@/lib/api/client'

export function useCases() {
  return useSWR('cases', fetchCases, { revalidateOnFocus: false })
}

export function useCaseReport(id: string) {
  return useSWR(['case-report', id], () => fetchCaseReport(id), {
    revalidateOnFocus: false,
  })
}
