const API_BASE_URL = process.env.API_BASE_URL ?? 'http://127.0.0.1:8001'

type RouteContext = {
  params: Promise<{ sessionId: string }>
}

export async function GET(_request: Request, context: RouteContext) {
  const { sessionId } = await context.params
  const response = await fetch(
    `${API_BASE_URL}/audit/sessions/${encodeURIComponent(sessionId)}/events`,
    {
      method: 'GET',
      cache: 'no-store',
    },
  )

  return Response.json(await response.json(), { status: response.status })
}
