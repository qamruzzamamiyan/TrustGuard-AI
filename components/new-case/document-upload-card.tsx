'use client'

import type { LucideIcon } from 'lucide-react'
import { cn } from '@/lib/utils'
import { formatBytes } from '@/lib/format'
import { Panel } from '@/components/shared/primitives'
import { FileDropZone } from './file-drop-zone'

export function DocumentUploadCard({
  field,
  title,
  label,
  description,
  dropHint,
  icon: Icon,
  files,
  onChange,
  required,
  error,
  disabled,
  notice,
}: {
  field: string
  title: string
  label: string
  description: string
  dropHint: string
  icon: LucideIcon
  files: File[]
  onChange: (files: File[]) => void
  required?: boolean
  error?: string
  disabled?: boolean
  notice?: React.ReactNode
}) {
  const totalBytes = files.reduce((sum, f) => sum + f.size, 0)

  return (
    <Panel data-field={field} aria-labelledby={`${field}-title`}>
      <div className="flex items-start gap-3 border-b border-border px-5 py-4">
        <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-foreground">
          <Icon className="size-4" aria-hidden="true" />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <h2 id={`${field}-title`} className="text-sm font-semibold text-foreground">
              {title}
            </h2>
            <span
              className={cn(
                'rounded-full px-2 py-0.5 text-[11px] font-medium',
                required ? 'bg-primary/10 text-accent-foreground' : 'bg-muted text-muted-foreground',
              )}
            >
              {required ? 'Required' : 'Optional'}
            </span>
          </div>
          <p className="mt-0.5 text-[13px] text-muted-foreground">
            <span className="font-medium text-foreground">{label}.</span> {description}
          </p>
        </div>
        {files.length > 0 && (
          <span className="hidden shrink-0 text-right text-xs text-muted-foreground tabular-nums sm:block">
            {files.length} file{files.length > 1 ? 's' : ''}
            <span className="block">{formatBytes(totalBytes)}</span>
          </span>
        )}
      </div>
      <div className={cn('flex flex-col gap-4 p-5', disabled && 'pointer-events-none opacity-60')} aria-disabled={disabled}>
        {notice}
        <FileDropZone
          label={title}
          description={dropHint}
          icon={Icon}
          files={files}
          onChange={onChange}
          required={required}
          error={error}
          hideLabel
        />
      </div>
    </Panel>
  )
}
