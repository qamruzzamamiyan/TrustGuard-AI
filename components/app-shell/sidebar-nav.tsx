'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import {
  ChartColumn,
  FilePlus2,
  History,
  LayoutDashboard,
  Settings2,
  ShieldCheck,
  type LucideIcon,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import { isApiConfigured, isLocalEngineMode } from '@/lib/api/config'

interface NavItem {
  href: string
  label: string
  icon: LucideIcon
  match: (path: string) => boolean
}

const NAV_GROUPS: { label: string; items: NavItem[] }[] = [
  {
    label: 'Workspace',
    items: [
      { href: '/', label: 'Overview', icon: LayoutDashboard, match: (p) => p === '/' },
      { href: '/cases/new', label: 'New Case', icon: FilePlus2, match: (p) => p === '/cases/new' },
      {
        href: '/cases',
        label: 'Case History',
        icon: History,
        match: (p) => p.startsWith('/cases') && p !== '/cases/new',
      },
    ],
  },
  {
    label: 'Insights',
    items: [
      { href: '/analytics', label: 'Analytics', icon: ChartColumn, match: (p) => p.startsWith('/analytics') },
      { href: '/settings', label: 'Settings', icon: Settings2, match: (p) => p.startsWith('/settings') },
    ],
  },
]

export function Logo() {
  return (
    <Link
      href="/"
      aria-label="TrustGuard AI home"
      className="flex items-center gap-3 rounded-lg outline-none focus-visible:ring-2 focus-visible:ring-sidebar-ring"
    >
      <span className="flex size-9 items-center justify-center rounded-[10px] bg-sidebar-primary text-sidebar-primary-foreground ring-1 ring-sidebar-primary-foreground/15 ring-inset">
        <ShieldCheck className="size-5" strokeWidth={2.25} aria-hidden="true" />
      </span>
      <span className="flex flex-col leading-none">
        <span className="text-[15px] font-semibold tracking-tight text-sidebar-accent-foreground">
          TrustGuard<span className="ml-1 font-mono text-[11px] font-medium tracking-normal text-sidebar-primary">AI</span>
        </span>
        <span className="mt-1 text-[11px] font-medium text-sidebar-muted">Policy decision engine</span>
      </span>
    </Link>
  )
}

export function SidebarNav({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname()
  const connected = isApiConfigured()

  return (
    <div className="flex h-full flex-col border-r border-sidebar-border bg-sidebar text-sidebar-foreground">
      <div className="flex h-18 items-center px-5">
        <Logo />
      </div>

      <nav aria-label="Main" className="flex flex-1 flex-col gap-6 overflow-y-auto px-3 pt-4">
        {NAV_GROUPS.map((group) => (
          <div key={group.label}>
            <p className="px-3 pb-2 text-[11px] font-semibold tracking-wider text-sidebar-muted uppercase">
              {group.label}
            </p>
            <ul className="flex flex-col gap-1">
              {group.items.map((item) => {
                const active = item.match(pathname)
                const Icon = item.icon
                return (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      onClick={onNavigate}
                      aria-current={active ? 'page' : undefined}
                      className={cn(
                        'group flex h-10 items-center gap-3 rounded-lg px-3 text-sm font-medium transition-colors duration-150 outline-none focus-visible:ring-2 focus-visible:ring-sidebar-ring',
                        active
                          ? 'bg-sidebar-primary/15 text-sidebar-accent-foreground ring-1 ring-sidebar-primary/25 ring-inset'
                          : 'text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-accent-foreground',
                      )}
                    >
                      <Icon
                        className={cn(
                          'size-4.5 shrink-0 transition-colors',
                          active ? 'text-sidebar-primary' : 'text-sidebar-muted group-hover:text-sidebar-foreground',
                        )}
                        aria-hidden="true"
                      />
                      <span className="flex-1">{item.label}</span>
                      {active && <span className="size-1.5 rounded-full bg-sidebar-primary" aria-hidden="true" />}
                    </Link>
                  </li>
                )
              })}
            </ul>
          </div>
        ))}
      </nav>

      <div className="px-3 pb-3">
        <div className="flex items-center gap-2.5 rounded-lg bg-sidebar-accent/60 px-3 py-2.5 text-xs ring-1 ring-sidebar-border ring-inset">
          <span className={cn('size-1.5 shrink-0 rounded-full', isLocalEngineMode() ? 'bg-warning' : connected ? 'bg-success' : 'bg-warning')} aria-hidden="true" />
          <span className="min-w-0">
            <span className="block font-medium text-sidebar-accent-foreground">
              {isLocalEngineMode() ? 'Local simulation' : connected ? 'Backend configured' : 'Sample mode'}
            </span>
            <span className="block text-sidebar-muted">{isLocalEngineMode() ? 'Fictional records · no payments' : connected ? 'API URL is set' : 'No backend connected'}</span>
          </span>
        </div>
      </div>

      <div className="flex items-center gap-3 border-t border-sidebar-border px-5 py-4">
        <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-sidebar-accent text-[13px] font-semibold text-sidebar-accent-foreground ring-1 ring-sidebar-border ring-inset">
          AD
        </span>
        <div className="min-w-0">
          <p className="truncate text-sm font-medium text-sidebar-accent-foreground">Admin</p>
          <p className="truncate text-xs text-sidebar-muted">admin@trustguard.ai</p>
        </div>
      </div>
    </div>
  )
}
