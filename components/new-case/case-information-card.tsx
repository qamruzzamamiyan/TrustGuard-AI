'use client'

import { ChevronDown } from 'lucide-react'
import { cn } from '@/lib/utils'
import { MESSAGE_MAX, REQUEST_TYPES, type NewCaseField, type NewCaseValues } from '@/lib/new-case'
import { Panel, PanelHeader } from '@/components/shared/primitives'
import { FormField, describedBy, inputClass } from './form-field'

const CASE_ID_HELP = 'Leave empty to auto-generate an ID when you submit.'

export function CaseInformationCard({
  values,
  errorFor,
  onChange,
  onBlur,
  disabled,
}: {
  values: NewCaseValues
  errorFor: (field: NewCaseField) => string | undefined
  onChange: <K extends NewCaseField>(field: K, value: NewCaseValues[K]) => void
  onBlur: (field: NewCaseField) => void
  disabled?: boolean
}) {
  const caseIdError = errorFor('caseId')
  const nameError = errorFor('customerName')
  const typeError = errorFor('requestType')
  const messageError = errorFor('customerMessage')
  const length = values.customerMessage.length
  const nearLimit = length > MESSAGE_MAX * 0.9

  return (
    <Panel>
      <PanelHeader
        title="Case information"
        description="Identify the case and paste the customer’s request exactly as received."
      />
      <fieldset disabled={disabled} className="grid gap-5 p-5 sm:grid-cols-2">
        <legend className="sr-only">Case information</legend>

        <FormField id="caseId" label="Case ID" error={caseIdError} help={CASE_ID_HELP}>
          <input
            id="caseId"
            value={values.caseId}
            onChange={(e) => onChange('caseId', e.target.value)}
            onBlur={() => onBlur('caseId')}
            placeholder="Auto-generated"
            autoComplete="off"
            spellCheck={false}
            maxLength={32}
            aria-invalid={Boolean(caseIdError)}
            aria-describedby={describedBy('caseId', caseIdError, CASE_ID_HELP)}
            className={inputClass(caseIdError, 'font-mono')}
          />
        </FormField>

        <FormField id="customerName" label="Customer name" error={nameError} required>
          <input
            id="customerName"
            value={values.customerName}
            onChange={(e) => onChange('customerName', e.target.value)}
            onBlur={() => onBlur('customerName')}
            placeholder="Jordan Ellis"
            autoComplete="off"
            required
            aria-invalid={Boolean(nameError)}
            aria-describedby={describedBy('customerName', nameError)}
            className={inputClass(nameError)}
          />
        </FormField>

        <FormField id="requestType" label="Request type" error={typeError} required className="sm:col-span-2">
          <div className="relative">
            <select
              id="requestType"
              value={values.requestType}
              onChange={(e) => onChange('requestType', e.target.value as NewCaseValues['requestType'])}
              onBlur={() => onBlur('requestType')}
              required
              aria-invalid={Boolean(typeError)}
              aria-describedby={describedBy('requestType', typeError)}
              className={inputClass(typeError, cn('appearance-none pr-9', !values.requestType && 'text-muted-foreground'))}
            >
              <option value="" disabled>
                Select a request type
              </option>
              {REQUEST_TYPES.map((type) => (
                <option key={type} value={type} className="text-foreground">
                  {type}
                </option>
              ))}
            </select>
            <ChevronDown
              className="pointer-events-none absolute top-1/2 right-3 size-4 -translate-y-1/2 text-muted-foreground"
              aria-hidden="true"
            />
          </div>
        </FormField>

        <FormField
          id="customerMessage"
          label="Customer message"
          error={messageError}
          required
          className="sm:col-span-2"
          hint={
            <span
              id="customerMessage-count"
              aria-live="polite"
              className={cn('text-xs tabular-nums', nearLimit ? 'text-warning' : 'text-muted-foreground')}
            >
              {length.toLocaleString()} / {MESSAGE_MAX.toLocaleString()}
            </span>
          }
        >
          <textarea
            id="customerMessage"
            value={values.customerMessage}
            onChange={(e) => onChange('customerMessage', e.target.value)}
            onBlur={() => onBlur('customerMessage')}
            rows={8}
            maxLength={MESSAGE_MAX}
            required
            placeholder="Paste the full message exactly as the customer sent it. Every statement in it is treated as an unverified claim until matched to an official record."
            aria-invalid={Boolean(messageError)}
            aria-describedby={[describedBy('customerMessage', messageError), 'customerMessage-count'].filter(Boolean).join(' ')}
            className={inputClass(messageError, 'h-auto min-h-40 resize-y py-2.5 leading-relaxed')}
          />
        </FormField>
      </fieldset>
    </Panel>
  )
}
