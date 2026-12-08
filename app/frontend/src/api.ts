import type {
  AuthResponse,
  FeedbackIn,
  FeedbackOut,
  Meta,
  ModifyConstraints,
  ModifyResponse,
  Profile,
  ProfileIn,
  Recipe,
  RecipePage,
  RecipeSummary,
  RecommendResponse,
  User,
} from './types'

const BASE = import.meta.env.VITE_API_BASE ?? '/api'

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

// --- auth token (set by the session provider) -------------------------------
let token: string | null = null
let onUnauthorized: (() => void) | null = null
export function setAuthToken(t: string | null) {
  token = t
}
export function setUnauthorizedHandler(fn: (() => void) | null) {
  onUnauthorized = fn
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(BASE + path, {
      ...init,
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(init?.headers ?? {}),
      },
    })
  } catch {
    throw new ApiError(0, "We can't reach TasteOS right now. Check your connection and try again.")
  }
  if (!res.ok) {
    let msg = res.statusText
    try {
      const body = await res.json()
      if (typeof body.detail === 'string') msg = body.detail
      else if (Array.isArray(body.detail)) msg = body.detail.map((d: { msg: string }) => d.msg.replace(/^Value error, /, '')).join('; ')
    } catch {
      /* not JSON */
    }
    if (res.status === 401 && token && onUnauthorized) onUnauthorized()
    throw new ApiError(res.status, msg)
  }
  return res.json() as Promise<T>
}

const json = (body: unknown) => JSON.stringify(body)
const qs = (params: Record<string, string | number | string[] | undefined>) => {
  const u = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === '') continue
    if (Array.isArray(v)) v.forEach((x) => u.append(k, x))
    else u.set(k, String(v))
  }
  const s = u.toString()
  return s ? `?${s}` : ''
}

export const api = {
  // public
  meta: () => req<Meta>('/meta'),
  personas: () => req<User[]>('/auth/personas'),
  recipes: (p: {
    q?: string; diet?: string[]; cuisine?: string; course?: string; exclude_allergen?: string[]
    limit?: number; offset?: number
  } = {}) =>
    req<RecipePage>(`/recipes${qs(p)}`),
  recipe: (id: number) => req<Recipe>(`/recipes/${id}`),
  ingredients: (q: string) => req<{ items: string[] }>(`/ingredients${qs({ q, limit: 10 })}`),

  // auth
  signup: (display_name: string, email: string, password: string) =>
    req<AuthResponse>('/auth/signup', { method: 'POST', body: json({ display_name, email, password }) }),
  login: (email: string, password: string) =>
    req<AuthResponse>('/auth/login', { method: 'POST', body: json({ email, password }) }),
  demo: (username: string) => req<AuthResponse>('/auth/demo', { method: 'POST', body: json({ username }) }),
  me: () => req<User>('/auth/me'),

  // signed-in user
  profile: (id: number) => req<Profile>(`/users/${id}/profile`),
  saveProfile: (id: number, p: ProfileIn) => req<Profile>(`/users/${id}/profile`, { method: 'PUT', body: json(p) }),
  pantry: (id: number) => req<{ items: string[] }>(`/users/${id}/pantry`),
  savePantry: (id: number, items: string[]) =>
    req<{ items: string[] }>(`/users/${id}/pantry`, { method: 'PUT', body: json({ items }) }),
  saved: (id: number) => req<RecipeSummary[]>(`/users/${id}/saved`),
  history: (id: number) => req<FeedbackOut[]>(`/users/${id}/feedback?limit=30`),
  recommend: (user_id: number, k = 12, exclude_recipe_ids: number[] = []) =>
    req<RecommendResponse>('/recommend', { method: 'POST', body: json({ user_id, k, exclude_recipe_ids }) }),
  modify: (recipe_id: number, user_id: number, constraints: ModifyConstraints) =>
    req<ModifyResponse>('/modify', { method: 'POST', body: json({ recipe_id, user_id, constraints }) }),
  feedback: (ev: FeedbackIn) => req<FeedbackOut>('/feedback', { method: 'POST', body: json(ev) }),
}

/** Fire-and-forget feedback (clicks, skips) - never block the UI on it. */
export function track(ev: FeedbackIn) {
  api.feedback(ev).catch((e) => console.warn('feedback failed', e))
}
