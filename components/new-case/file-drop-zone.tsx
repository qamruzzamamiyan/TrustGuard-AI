'use client'

import { useId, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { FileJson, FileText, FileType2, UploadCloud, X, type LucideIcon } from 'lucide-react'
import { cn } from '@/lib/utils'
import { formatBytes } from '@/lib/format'

export const ACCEPTED_EXTENSIONS = ['.pdf', '.txt', '.json']
export const MAX_FILE_BYTES = 10 * 1024 * 1024
const MAX_FILES = 10

const ICONS: Record<string, LucideIcon> = { pdf: FileType2, json: FileJson, txt: FileText }

function extensionOf(name: string) {
  return name.slice(name.lastIndexOf('.')).toLowerCase()
}

export function FileDropZone({
  label,
  description,
  icon: Icon,
  files,
  onChange,
  required,
  error,
  hideLabel,
}: {
  label: string
  description: string
  icon: LucideIcon
  files: File[]
  onChange: (files: File[]) => void
  required?: boolean
  error?: string
  hideLabel?: boolean
}) {
  const inputId = useId()
  const inputRef = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)
  const [rejected, setRejected] = useState<string | null>(null)

  const addFiles = (incoming: FileList | null) => {
    if (!incoming) return
    const accepted: File[] = []
    const problems: string[] = []
    for (const file of Array.from(incoming)) {
      if (!ACCEPTED_EXTENSIONS.includes(extensionOf(file.name))) {
        problems.push(`${file.name} is not a PDF, TXT or JSON file`)
      } else if (file.size > MAX_FILE_BYTES) {
        problems.push(`${file.name} exceeds 10 MB`)
      } else if (!files.some((f) => f.name === file.name && f.size === file.size)) {
        accepted.push(file)
      }
    }
    const next = [...files, ...accepted].slice(0, MAX_FILES)
    if (files.length + accepted.length > MAX_FILES) problems.push(`Maximum ${MAX_FILES} files`)
    setRejected(problems.length ? problems.join(' · ') : null)
    onChange(next)
  }

  const message = error ?? rejected

  return (
    <div className="flex flex-col gap-2">
      <div className={cn('flex items-baseline justify-between gap-2', hideLabel && 'sr-only')}>
        <label htmlFor={inputId} className="text-sm font-medium text-foreground">
          {label}
          {required ? (
            <span className="ml-0.5 text-destructive" aria-hidden="true">*</span>
          ) : (
            <span className="ml-1.5 text-xs font-normal text-muted-foreground">Optional</span>
          )}
        </label>
        {files.length > 0 && (
          <span className="text-xs text-muted-foreground tabular-nums">{files.length} file{files.length > 1 ? 's' : ''}</span>
        )}
      </div>

      <div
        onDragOver={(e) => {
          e.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault()
          setDragging(false)
          addFiles(e.dataTransfer.files)
        }}
        onClick={() => inputRef.current?.click()}
        className={cn(
          'group flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border border-dashed px-4 py-6 text-center transition-colors',
          dragging
            ? 'border-primary bg-accent'
            : message
              ? 'border-destructive/50 bg-destructive/5'
              : 'border-input bg-background hover:border-primary/50 hover:bg-accent/50',
        )}
      >
        <span className="flex size-10 items-center justify-center rounded-lg bg-card text-primary shadow-card ring-1 ring-border">
          <Icon className="size-4.5" aria-hidden="true" />
        </span>
        <p className="text-sm text-foreground">
          <span className="font-medium text-accent-foreground">Click to upload</span> or drag and drop
        </p>
        <p className="text-xs text-muted-foreground">{description}</p>
        <input
          ref={inputRef}
          id={inputId}
          type="file"
          multiple
          accept=".pdf,.txt,.json,application/pdf,text/plain,application/json"
          className="sr-only"
          aria-invalid={Boolean(message)}
          aria-describedby={message ? `${inputId}-error` : undefined}
          onClick={(e) => e.stopPropagation()}
          onChange={(e) => {
            addFiles(e.target.files)
            e.target.value = ''
          }}
        />
      </div>

      {message && (
        <p id={`${inputId}-error`} className="text-xs text-destructive">{message}</p>
      )}

      <ul className="flex flex-col gap-1.5">
        <AnimatePresence initial={false}>
          {files.map((file) => {
            const ext = extensionOf(file.name).slice(1)
            const FileIcon = ICONS[ext] ?? FileText
            return (
              <motion.li
                key={`${file.name}-${file.size}`}
                layout
                initial={{ opacity: 0, y: -4 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, height: 0 }}
                className="flex items-center gap-3 rounded-lg border border-border bg-card px-3 py-2"
              >
                <FileIcon className="size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
                <span className="min-w-0 flex-1 truncate text-[13px] text-foreground">{file.name}</span>
                <span className="font-mono text-[11px] uppercase text-muted-foreground">{ext}</span>
                <span className="text-xs text-muted-foreground tabular-nums">{formatBytes(file.size)}</span>
                <button
                  type="button"
                  onClick={() => onChange(files.filter((f) => f !== file))}
                  className="flex size-6 items-center justify-center rounded-md text-muted-foreground hover:bg-muted hover:text-foreground"
                  aria-label={`Remove ${file.name}`}
                >
                  <X className="size-3.5" aria-hidden="true" />
                </button>
              </motion.li>
            )
          })}
        </AnimatePresence>
      </ul>
    </div>
  )
}
