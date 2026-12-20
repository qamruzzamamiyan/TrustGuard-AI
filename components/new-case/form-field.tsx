import { cn } from '@/lib/utils'

export function inputClass(error?: string, extra?: string) {
  return cn(
    'h-10 w-full rounded-lg border bg-card px-3 text-sm text-foreground shadow-card outline-none transition-colors placeholder:text-muted-foreground/70 focus-visible:ring-3 disabled:cursor-not-allowed disabled:opacity-60',
    error
      ? 'border-destructive/60 focus-visible:ring-destructive/15'
      : 'border-input focus-visible:border-primary focus-visible:ring-primary/15',
    extra,
  )
}

export function FormField({
  id,
  label,
  error,
  hint,
  help,
  required,
  className,
  children,
}: {
  id: string
  label: string
  error?: string
  hint?: React.ReactNode
  help?: string
  required?: boolean
  className?: string
  children: React.ReactNode
}) {
  return (
    <div data-field={id} className={cn('flex flex-col gap-1.5', className)}>
      <div className="flex items-baseline justify-between gap-3">
        <label htmlFor={id} className="text-sm font-medium text-foreground">
          {label}
          {required ? (
            <span className="ml-0.5 text-destructive" aria-hidden="true">*</span>
          ) : (
            <span className="ml-1.5 text-xs font-normal text-muted-foreground">Optional</span>
          )}
        </label>
        {hint}
      </div>
      {children}
      {error ? (
        <p id={`${id}-error`} className="text-xs text-destructive">{error}</p>
      ) : (
        help && <p id={`${id}-help`} className="text-xs text-muted-foreground">{help}</p>
      )}
    </div>
  )
}

export function describedBy(id: string, error?: string, help?: string) {
  if (error) return `${id}-error`
  return help ? `${id}-help` : undefined
}
