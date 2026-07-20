const API_BASE_URL = process.env.API_BASE_URL ?? 'http://127.0.0.1:8001'

export async function POST() {
  const response = await fetch(`${API_BASE_URL}/demo/seed`, {
    method: 'POST',
    cache: 'no-store',
  })

  return Response.json(await response.json(), { status: response.status })
}
