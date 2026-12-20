import { createHash, timingSafeEqual } from 'node:crypto'

export function hosted() {
  return process.env.VERCEL === '1' || process.env.TRUSTGUARD_HOSTED === '1'
}

export function authorize(request: Request): Response | null {
  if (!hosted()) return null
  const password = process.env.DEMO_PASSWORD || ''
  const user = process.env.DEMO_USERNAME || 'judge'
  const token = process.env.TRUSTGUARD_SERVICE_TOKEN || ''
  const publicDemo = process.env.TRUSTGUARD_PUBLIC_DEMO === '1'
  if ((!publicDemo && password.length < 16) || token.length < 32 || !process.env.TRUSTGUARD_BACKEND_URL)
    return new Response('Hosted demo is not configured.', {status: 503, headers: {'Cache-Control': 'no-store'}})
  if (publicDemo) return null
  const expected = 'Basic ' + Buffer.from(user + ':' + password).toString('base64')
  const hash = (s: string) => createHash('sha256').update(s).digest()
  if (!timingSafeEqual(hash(request.headers.get('authorization') || ''), hash(expected)))
    return new Response('TrustGuard demo login required.', {status: 401, headers: {
      'WWW-Authenticate': 'Basic realm="TrustGuard Demo", charset="UTF-8"', 'Cache-Control': 'no-store'
    }})
  return null
}
