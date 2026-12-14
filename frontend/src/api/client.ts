// Единственное место, где задаётся адрес API (без повторения URL по коду).
export const API_URL: string = import.meta.env.VITE_API_URL ?? '/api'

const TOKEN_KEY = 'edupredict.token'

export const tokenStore = {
  get: (): string | null => {
    try { return localStorage.getItem(TOKEN_KEY) } catch { return null }
  },
  set: (t: string) => { try { localStorage.setItem(TOKEN_KEY, t) } catch { /* приватный режим */ } },
  clear: () => { try { localStorage.removeItem(TOKEN_KEY) } catch { /* ignore */ } },
}

/** Ошибка API в едином формате бэкенда: {error: {code, message, details}} */
export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string, public details: Record<string, string> = {}) {
    super(message)
  }
}

type Options = { method?: string; body?: unknown; form?: FormData; raw?: boolean }

export async function api<T>(path: string, opts: Options = {}): Promise<T> {
  const headers: Record<string, string> = {}
  const token = tokenStore.get()
  if (token) headers.Authorization = `Bearer ${token}`
  let body: BodyInit | undefined
  if (opts.form) body = opts.form
  else if (opts.body !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(opts.body)
  }
  let res: Response
  try {
    res = await fetch(`${API_URL}${path}`, { method: opts.method ?? (body ? 'POST' : 'GET'), headers, body })
  } catch {
    throw new ApiError(0, 'NETWORK', 'Сервер недоступен. Проверьте, что бэкенд запущен, и попробуйте ещё раз.')
  }
  if (res.status === 401 && token) {
    tokenStore.clear()
    window.dispatchEvent(new Event('edupredict:logout'))
  }
  if (!res.ok) {
    let data: { error?: { code?: string; message?: string; details?: Record<string, string> } } = {}
    try { data = await res.json() } catch { /* не JSON */ }
    const e = data.error ?? {}
    throw new ApiError(res.status, e.code ?? 'HTTP_ERROR', e.message ?? `Ошибка ${res.status}`, normalizeDetails(e.details))
  }
  if (res.status === 204) return undefined as T
  if (opts.raw) return (await res.text()) as T
  return (await res.json()) as T
}

function normalizeDetails(d: unknown): Record<string, string> {
  if (!d || typeof d !== 'object') return {}
  const out: Record<string, string> = {}
  for (const [k, v] of Object.entries(d as Record<string, unknown>)) out[k] = Array.isArray(v) ? v.join(', ') : String(v)
  return out
}

export function errorText(e: unknown): string {
  return e instanceof ApiError ? `${e.message}${e.status ? ` (${e.status})` : ''}` : 'Неизвестная ошибка'
}
