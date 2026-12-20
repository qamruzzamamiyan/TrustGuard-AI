import Link from 'next/link'
import { cn } from '@/lib/utils'

const VARIANTS = {
  primary:
    'bg-primary text-primary-foreground shadow-sm hover:bg-primary/90 focus-visible:ring-primary/40',
  prominent:
    'h-11 px-5 bg-primary text-primary-foreground shadow-primary hover:bg-primary/90 hover:-translate-y-px active:translate-y-0 transition-[background-color,transform] focus-visible:ring-primary/40',
  outline:
    'border border-border bg-card text-foreground hover:bg-muted focus-visible:ring-ring/30',
  ghost: 'text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:ring-ring/30',
} as const

export type ActionVariant = keyof typeof VARIANTS

export function actionClasses(variant: ActionVariant = 'primary', className?: string) {
  return cn(
    'inline-flex h-10 items-center justify-center gap-2 rounded-lg px-4 text-sm font-medium whitespace-nowrap transition-colors outline-none focus-visible:ring-3 disabled:pointer-events-none disabled:opacity-60 [&_svg]:size-4 [&_svg]:shrink-0',
    VARIANTS[variant],
    className,
  )
}

export function LinkButton({
  href,
  variant = 'primary',
  className,
  children,
}: {
  href: string
  variant?: ActionVariant
  className?: string
  children: React.ReactNode
}) {
  return (
    <Link href={href} className={actionClasses(variant, className)}>
      {children}
    </Link>
  )
}
