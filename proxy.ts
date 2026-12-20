import { NextResponse, type NextRequest } from 'next/server'
import { authorize } from './lib/hosted-auth'

export function proxy(request: NextRequest) {
  return authorize(request) || NextResponse.next()
}

export const config = {
  matcher: ['/((?!_next/static|_next/image|favicon.ico).*)'],
}
