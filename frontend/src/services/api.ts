const API_BASE = import.meta.env.VITE_API_BASE_URL || ''

const TOKEN_KEY = 'cloudpulse_jwt_token'

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setStoredToken(token: string | null): void {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export async function apiRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken()
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options.headers as Record<string, string>) || {}),
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }
  const resp = await fetch(`${API_BASE}${path}`, { ...options, headers })
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`
    try {
      const errBody = await resp.json()
      detail = errBody.detail || errBody.error || detail
    } catch {
      // ignore non-json error bodies
    }
    if (resp.status === 401 && path !== '/api/auth/login') {
      setStoredToken(null)
    }
    throw new ApiError(resp.status, detail)
  }
  return resp.json() as Promise<T>
}
