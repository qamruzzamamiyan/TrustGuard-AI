import type { Metadata, Viewport } from 'next'
import { AppShell } from '@/components/app-shell/app-shell'
import './globals.css'

export const metadata: Metadata = {
  title: {
    default: 'TrustGuard AI — Policy Verification & Decision Engine',
    template: '%s · TrustGuard AI',
  },
  description:
    'TrustGuard AI evaluates customer support requests against official policies and verified transaction records, separating verified facts from unverified customer claims.',
  generator: 'v0.app',
  icons: {
    icon: [
      { url: '/icon-light-32x32.png', media: '(prefers-color-scheme: light)' },
      { url: '/icon-dark-32x32.png', media: '(prefers-color-scheme: dark)' },
      { url: '/icon.svg', type: 'image/svg+xml' },
    ],
    apple: '/apple-icon.png',
  },
}

export const viewport: Viewport = {
  colorScheme: 'light',
  themeColor: '#10172a',
}

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode
}>) {
  return (
    <html lang="en" className="bg-background">
      <body className="font-sans antialiased">
        <AppShell>{children}</AppShell>
      </body>
    </html>
  )
}
