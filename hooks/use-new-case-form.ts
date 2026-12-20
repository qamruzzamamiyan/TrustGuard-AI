'use client'

import { useMemo, useState } from 'react'
import { useRouter } from 'next/navigation'
import { submitCaseForAnalysis, type SubmissionResult } from '@/lib/api/client'
import {
  EMPTY_NEW_CASE,
  REQUIRED_CHECKS,
  generateCaseId,
  validateNewCase,
  type NewCaseField,
  type NewCaseValues,
} from '@/lib/new-case'

type Status = 'idle' | 'submitting' | 'done'

export function useNewCaseForm() {
  const router = useRouter()
  const [values, setValues] = useState<NewCaseValues>(EMPTY_NEW_CASE)
  const [touched, setTouched] = useState<Partial<Record<NewCaseField, boolean>>>({})
  const [status, setStatus] = useState<Status>('idle')
  const [result, setResult] = useState<SubmissionResult | null>(null)
  const [submitError, setSubmitError] = useState<string | null>(null)

  const errors = useMemo(() => validateNewCase(values), [values])
  const isValid = Object.keys(errors).length === 0
  const missing = REQUIRED_CHECKS.filter((c) => errors[c.field])

  const setField = <K extends NewCaseField>(key: K, value: NewCaseValues[K]) => {
    setValues((prev) => ({ ...prev, [key]: value }))
    if (Array.isArray(value)) setTouched((t) => ({ ...t, [key]: true }))
  }

  const touch = (key: NewCaseField) => setTouched((t) => (t[key] ? t : { ...t, [key]: true }))

  /** Errors are only shown once the user has interacted with a field. */
  const visibleError = (key: NewCaseField) => (touched[key] ? errors[key] : undefined)

  const reset = () => {
    setValues(EMPTY_NEW_CASE)
    setTouched({})
    setStatus('idle')
    setResult(null)
    setSubmitError(null)
  }

  const submit = async () => {
    if (!isValid || status === 'submitting') return
    setSubmitError(null)
    setStatus('submitting')
    const caseId = values.caseId.trim() || generateCaseId()
    try {
      const outcome = await submitCaseForAnalysis({
        caseId,
        customerName: values.customerName.trim(),
        requestType: values.requestType,
        customerMessage: values.customerMessage,
        policyFiles: values.policyFiles,
        transactionFiles: values.transactionFiles,
        exceptionFiles: values.exceptionFiles,
      })
      if (outcome.mode === 'live') {
        router.push(`/cases/${encodeURIComponent(outcome.caseId)}/analysis`)
        return
      }
      setValues((prev) => ({ ...prev, caseId }))
      setResult(outcome)
      setStatus('done')
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : 'Submission failed.')
      setStatus('idle')
    }
  }

  return {
    values,
    errors,
    visibleError,
    setField,
    touch,
    isValid,
    missing,
    status,
    result,
    submitError,
    submit,
    reset,
  }
}
