'use client'

import { useState } from 'react'
import { CheckCircle2, Loader2, PlugZap, XCircle } from 'lucide-react'
import { apiConfig, isApiConfigured, isLocalEngineMode } from '@/lib/api/config'
import { checkHealth } from '@/lib/api/client'
import { PageHeader, Panel, PanelHeader } from '@/components/shared/primitives'
import { actionClasses } from '@/components/shared/link-button'

type HealthState =
  | { kind: 'idle' }
  | { kind: 'checking' }
  | { kind: 'ok'; latencyMs: number }
  | { kind: 'error'; message: string }

export function SettingsView() {
  const configured = isApiConfigured()
  const [health, setHealth] = useState<HealthState>({ kind: 'idle' })

  const runCheck = async () => {
    setHealth({ kind: 'checking' })
    try {
      const r = await checkHealth()
      setHealth({ kind: 'ok', latencyMs: r.latencyMs })
    } catch (e) {
      setHealth({ kind: 'error', message: e instanceof Error ? e.message : 'Unknown error' })
    }
  }

  const endpoints = [
    ['Health', 'GET', apiConfig.endpoints.health],
    ['Analyze case', 'POST', apiConfig.endpoints.analyze],
    ['List cases', 'GET', apiConfig.endpoints.cases],
    ['Case report', 'GET', apiConfig.endpoints.caseReport(':id')],
  ]

  return (
    <>
      <PageHeader title="Settings" description="Connection to the TrustGuard analysis backend." />

      <div className="grid gap-6 xl:grid-cols-3">
        <div className="flex flex-col gap-6 xl:col-span-2">
          <Panel>
            <PanelHeader
              title="Analysis service"
              description="Decisions come from the analysis service, never from the frontend."
              action={
                <button
                  type="button"
                  onClick={runCheck}
                  disabled={!configured || health.kind === 'checking'}
                  className={actionClasses('outline', 'h-8 px-3')}
                >
                  {health.kind === 'checking' ? <Loader2 className="animate-spin" aria-hidden="true" /> : <PlugZap aria-hidden="true" />}
                  Test connection
                </button>
              }
            />
            <dl className="grid gap-4 p-5 sm:grid-cols-2">
              <div>
                <dt className="text-xs text-muted-foreground">Base URL</dt>
                <dd className="mt-1 font-mono text-[13px] break-all text-foreground">
                  {configured ? (apiConfig.baseUrl || 'Same-origin /api → local FastAPI backend') : 'Not configured'}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-muted-foreground">Request timeout</dt>
                <dd className="mt-1 text-[13px] text-foreground tabular-nums">{Math.round(apiConfig.timeoutMs / 1000)}s</dd>
              </div>
            </dl>
            <div className="px-5 pb-5" aria-live="polite">
              {!configured && (
                <p className="rounded-lg bg-warning/5 p-3 text-[13px] leading-relaxed text-muted-foreground ring-1 ring-warning/25 ring-inset">
                  Set <code className="font-mono text-foreground">NEXT_PUBLIC_TRUSTGUARD_API_URL</code> in the project’s Vars to connect. Until then, dashboards show labelled sample data and new analyses report that the service is unavailable.
                </p>
              )}
              {health.kind === 'ok' && (
                <p className="flex items-center gap-2 text-[13px] text-success">
                  <CheckCircle2 className="size-4" aria-hidden="true" />
                  Connected · {health.latencyMs} ms
                </p>
              )}
              {health.kind === 'error' && (
                <p role="alert" className="flex items-center gap-2 text-[13px] text-destructive">
                  <XCircle className="size-4" aria-hidden="true" />
                  {health.message}
                </p>
              )}
            </div>
          </Panel>

          <Panel>
            <PanelHeader title="Endpoints" description="Defined in lib/api/config.ts" />
            <div className="overflow-x-auto">
              <table className="w-full min-w-[480px] text-sm">
                <caption className="sr-only">Configured API endpoints</caption>
                <tbody>
                  {endpoints.map(([name, method, path]) => (
                    <tr key={name} className="border-b border-border last:border-0">
                      <th scope="row" className="px-5 py-3 text-left text-[13px] font-medium text-foreground">{name}</th>
                      <td className="px-5 py-3">
                        <span className="rounded bg-muted px-1.5 py-0.5 font-mono text-[11px] font-semibold text-muted-foreground">{method}</span>
                      </td>
                      <td className="px-5 py-3 font-mono text-[13px] text-muted-foreground">{path}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>
        </div>

        <Panel>
          <PanelHeader title={isLocalEngineMode() ? "Local fixture protocol" : "Multipart fields"} description={isLocalEngineMode() ? "JSON using server-owned fictional records" : "Sent to the analyze endpoint"} />
          <ul className="flex flex-col p-5 text-[13px]">
            {Object.entries(isLocalEngineMode() ? { caseId: "caseId", fixtureId: "fixtureId", customerName: "customerName", requestType: "requestType (Refund)", customerMessage: "customerMessage" } : apiConfig.formFields).map(([k, v]) => (
              <li key={k} className="flex items-center justify-between gap-3 border-b border-border py-2 last:border-0">
                <span className="text-muted-foreground">{k}</span>
                <span className="font-mono text-foreground">{v}</span>
              </li>
            ))}
          </ul>
          <p className="px-5 pb-5 text-xs leading-relaxed text-muted-foreground">
            Response field mapping and decision aliases live in the same config file, so the backend contract can change without touching UI components.
          </p>
        </Panel>
      </div>
    </>
  )
}
