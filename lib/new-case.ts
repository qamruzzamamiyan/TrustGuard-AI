export const REQUEST_TYPES = ['Refund', 'Chargeback', 'Warranty', 'Goodwill credit', 'Other'] as const
export type RequestTypeOption = (typeof REQUEST_TYPES)[number]

export const MESSAGE_MIN = 20
export const MESSAGE_MAX = 5000
export const NAME_MAX = 120

export interface NewCaseValues {
  caseId: string
  customerName: string
  requestType: RequestTypeOption | ''
  customerMessage: string
  policyFiles: File[]
  transactionFiles: File[]
  exceptionFiles: File[]
}

export type NewCaseField = keyof NewCaseValues
export type NewCaseErrors = Partial<Record<NewCaseField, string>>

export const EMPTY_NEW_CASE: NewCaseValues = {
  caseId: '',
  customerName: '',
  requestType: '',
  customerMessage: '',
  policyFiles: [],
  transactionFiles: [],
  exceptionFiles: [],
}

/** Order matters: it drives focus on submit and the readiness checklist. */
export const REQUIRED_CHECKS: { field: NewCaseField; label: string }[] = [
  { field: 'customerName', label: 'Customer name' },
  { field: 'requestType', label: 'Request type' },
  { field: 'customerMessage', label: 'Customer message' },
  { field: 'policyFiles', label: 'Policy documents' },
  { field: 'transactionFiles', label: 'Transaction records' },
]

const CASE_ID_PATTERN = /^[A-Za-z0-9_-]{3,32}$/

export function validateNewCase(v: NewCaseValues): NewCaseErrors {
  const e: NewCaseErrors = {}
  const caseId = v.caseId.trim()
  if (caseId && !CASE_ID_PATTERN.test(caseId)) {
    e.caseId = 'Use 3–32 letters, numbers, dashes or underscores — or leave empty to auto-generate.'
  }

  const name = v.customerName.trim()
  if (name.length < 2) e.customerName = 'Enter the customer’s full name.'
  else if (name.length > NAME_MAX) e.customerName = `Name must be under ${NAME_MAX} characters.`

  if (!v.requestType) e.requestType = 'Select the type of request.'

  const message = v.customerMessage.trim()
  if (message.length < MESSAGE_MIN) {
    e.customerMessage = `Paste the full customer message (at least ${MESSAGE_MIN} characters).`
  } else if (v.customerMessage.length > MESSAGE_MAX) {
    e.customerMessage = `Maximum ${MESSAGE_MAX.toLocaleString()} characters.`
  }

  if (v.policyFiles.length === 0) e.policyFiles = 'Upload at least one official policy document.'
  if (v.transactionFiles.length === 0) e.transactionFiles = 'Upload at least one verified transaction record.'
  return e
}

export function generateCaseId(now = new Date()) {
  const date = now.toISOString().slice(2, 10).replace(/-/g, '')
  const suffix = crypto.getRandomValues(new Uint32Array(1))[0].toString(36).slice(0, 4).toUpperCase()
  return `TG-${date}-${suffix}`
}
