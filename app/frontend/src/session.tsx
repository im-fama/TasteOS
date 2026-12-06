import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, setAuthToken, setUnauthorizedHandler } from './api'
import type { AuthResponse, Meta, User } from './types'

interface Session {
  user: User | null
  meta: Meta | null
  saved: Set<number>
  /** true right after an explicit sign-out (guards send you to the landing page, not /login) */
  signedOut: boolean
  signIn: (auth: AuthResponse) => void
  signOut: () => void
  refreshUser: () => Promise<void>
  toggleSaved: (recipeId: number) => Promise<void>
}

const Ctx = createContext<Session | null>(null)
const KEY = 'tasteos.session'

interface Stored {
  token: string
  user: User
}

function load(): Stored | null {
  try {
    const raw = localStorage.getItem(KEY)
    return raw ? (JSON.parse(raw) as Stored) : null
  } catch {
    return null
  }
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [stored, setStored] = useState<Stored | null>(() => {
    const s = load()
    setAuthToken(s?.token ?? null)
    return s
  })
  const [meta, setMeta] = useState<Meta | null>(null)
  const [saved, setSaved] = useState<Set<number>>(new Set())
  const [signedOut, setSignedOut] = useState(false)
  const user = stored?.user ?? null

  const persist = (s: Stored | null) => {
    if (s) localStorage.setItem(KEY, JSON.stringify(s))
    else localStorage.removeItem(KEY)
    setAuthToken(s?.token ?? null)
    setStored(s)
  }

  const signOut = useCallback(() => {
    persist(null)
    setSaved(new Set())
    setSignedOut(true)
  }, [])

  useEffect(() => {
    setUnauthorizedHandler(signOut)
    api.meta().then(setMeta).catch(() => setMeta(null))
    // Re-validate a stored session (token may have expired or the DB been reset).
    if (load()) api.me().then((u) => setStored((s) => (s ? { ...s, user: u } : s))).catch(() => {})
    return () => setUnauthorizedHandler(null)
  }, [signOut])

  useEffect(() => {
    if (!user) return
    api.saved(user.id).then((r) => setSaved(new Set(r.map((x) => x.recipe_id)))).catch(() => {})
  }, [user?.id]) // eslint-disable-line react-hooks/exhaustive-deps

  const signIn = (auth: AuthResponse) => {
    setSignedOut(false)
    persist({ token: auth.token, user: auth.user })
  }

  const refreshUser = useCallback(async () => {
    const u = await api.me()
    setStored((s) => {
      if (!s) return s
      const next = { ...s, user: u }
      localStorage.setItem(KEY, JSON.stringify(next))
      return next
    })
  }, [])

  const toggleSaved = useCallback(
    async (recipeId: number) => {
      if (!user) return
      const isSaved = saved.has(recipeId)
      const next = new Set(saved)
      if (isSaved) next.delete(recipeId)
      else next.add(recipeId)
      setSaved(next) // optimistic
      try {
        await api.feedback({ user_id: user.id, recipe_id: recipeId, event_type: isSaved ? 'unsave' : 'save' })
      } catch {
        setSaved(saved) // roll back
      }
    },
    [saved, user],
  )

  const value = useMemo(
    () => ({ user, meta, saved, signedOut, signIn, signOut, refreshUser, toggleSaved }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [user, meta, saved, signedOut, signOut, refreshUser, toggleSaved],
  )
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

export function useSession() {
  const s = useContext(Ctx)
  if (!s) throw new Error('useSession outside SessionProvider')
  return s
}
