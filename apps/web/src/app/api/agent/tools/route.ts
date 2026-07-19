const API_BASE_URL = process.env.API_BASE_URL ?? 'http://127.0.0.1:8001'

export async function GET() {
  const response = await fetch(`${API_BASE_URL}/agent/tools`, {
    method: 'GET',
    cache: 'no-store',
  })

  return Response.json(await response.json(), { status: response.status })
}
