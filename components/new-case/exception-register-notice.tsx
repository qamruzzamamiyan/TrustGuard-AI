import { CircleCheck, TriangleAlert } from 'lucide-react'

export function ExceptionRegisterNotice({ fileCount }: { fileCount: number }) {
  if (fileCount > 0) {
    return (
      <div role="status" className="flex items-start gap-2.5 rounded-lg border border-success/25 bg-success/5 px-3.5 py-3">
        <CircleCheck className="mt-0.5 size-4 shrink-0 text-success" aria-hidden="true" />
        <p className="text-[13px] leading-relaxed text-muted-foreground">
          <span className="font-semibold text-foreground">Exception register provided.</span> Approved exceptions in{' '}
          {fileCount === 1 ? 'this file' : `these ${fileCount} files`} will be checked before a decision is made.
        </p>
      </div>
    )
  }

  return (
    <div role="status" className="flex items-start gap-2.5 rounded-lg border border-warning/30 bg-warning/5 px-3.5 py-3">
      <TriangleAlert className="mt-0.5 size-4 shrink-0 text-warning" aria-hidden="true" />
      <p className="text-[13px] leading-relaxed text-muted-foreground">
        <span className="font-semibold text-foreground">Exception register missing.</span> Exception verification will be
        marked <span className="font-medium text-foreground">unavailable</span>, and no approved exception can be applied
        to this case. Customer claims of prior agreements will remain unverified.
      </p>
    </div>
  )
}
