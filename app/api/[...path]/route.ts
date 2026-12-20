import { authorize, hosted } from '@/lib/hosted-auth'

export const runtime = 'nodejs'
export const maxDuration = 60
export const dynamic = 'force-dynamic'

const MAX_BODY = 4 * 1024 * 1024
type Context = { params: Promise<{ path: string[] }> }

async function relay(request: Request, context: Context) {
  const denied = authorize(request)
  if (denied) return denied
  const { path } = await context.params
  const endpoint = path.join('/')
  const allowed = request.method === 'GET'
    ? ['health', 'fixtures', 'cases'].includes(endpoint) || /^cases\/[A-Za-z0-9_-]{3,32}\/report$/.test(endpoint)
    : request.method === 'POST' && ['cases/analyze', 'cases/analyze-fixture'].includes(endpoint)
  const fail = (status: number, message: string) => Response.json({ message }, {status, headers: {'Cache-Control': 'no-store'}})
  if (!allowed) return fail(404, 'Unknown API endpoint.')
  const cloud = hosted()
  if (request.method === 'POST' && cloud) {
    const origin = request.headers.get('origin')
    const host = request.headers.get('host')
    const scheme = process.env.VERCEL === '1' ? 'https' : 'http'
    const expectedOrigin = host ? scheme + '://' + host : new URL(request.url).origin
    if (request.headers.get('sec-fetch-site') === 'cross-site' ||
        (origin && origin !== expectedOrigin))
      return fail(403, 'Cross-origin submission is not allowed.')
  }
  try {
    const base = new URL(cloud ? process.env.TRUSTGUARD_BACKEND_URL! :
      process.env.TRUSTGUARD_ENGINE_URL || 'http://127.0.0.1:8000')
    if (process.env.VERCEL === '1' && base.protocol !== 'https:')
      return fail(503, 'Hosted backend must use HTTPS.')
    const url = new URL('/api/' + endpoint, base)
    url.search = new URL(request.url).search
    const headers = new Headers()
    const contentType = request.headers.get('content-type')
    if (contentType) headers.set('content-type', contentType)
    if (cloud) headers.set('authorization', 'Bearer ' + process.env.TRUSTGUARD_SERVICE_TOKEN)
    let body: ArrayBuffer | undefined
    if (request.method === 'POST') {
      if (cloud && Number(request.headers.get('content-length') || 0) > MAX_BODY)
        return fail(413, 'Combined files must be under 3 MB.')
      body = await request.arrayBuffer()
      if (cloud && body.byteLength > MAX_BODY)
        return fail(413, 'Combined files must be under 3 MB.')
    }
    const upstream = await fetch(url, { method: request.method, headers, body, cache: 'no-store',
      redirect: 'error', signal: AbortSignal.timeout(55000) })
    return new Response(upstream.body, { status: upstream.status, headers: {
      'Content-Type': upstream.headers.get('content-type') || 'application/json',
      'Cache-Control': 'private, no-store',
    }})
  } catch {
    return fail(502, 'Analysis backend is unavailable. Check deployment configuration and try again.')
  }
}

export const GET = relay
export const POST = relay
