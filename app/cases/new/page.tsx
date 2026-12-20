import type { Metadata } from 'next'
import { PageHeader } from '@/components/shared/primitives'
import { NewCaseForm } from '@/components/new-case/new-case-form'

export const metadata: Metadata = { title: 'New Case' }

export default function NewCasePage() {
  return (
    <>
      <PageHeader
        title="New case"
        description="Submit a customer request with the official records needed to verify it."
      />
      <NewCaseForm />
    </>
  )
}
