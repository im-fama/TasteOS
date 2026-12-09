import { ArrowRight, Eye, EyeOff, Quote } from 'lucide-react'
import { useEffect, useState, type ReactNode } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { SHOWCASE, type Showcase } from '../brand'
import { Button, Logo } from '../components/ui'
import { useSession } from '../session'
import type { AuthResponse, User } from '../types'

/** Split-screen shell shared by /login and /signup. */
function AuthShell({ title, subtitle, children, photo, quote }: { title: string; subtitle: string; children: ReactNode; photo: Showcase; quote: string }) {
  const [failed, setFailed] = useState(false)

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="flex flex-col px-6 py-8 sm:px-12">
        <Logo />
        <div className="mx-auto flex w-full max-w-md flex-1 flex-col justify-center py-12 animate-fade-up">
          <h1 className="text-4xl font-semibold">{title}</h1>
          <p className="mt-2 text-ink-500">{subtitle}</p>
          <div className="mt-8">{children}</div>
        </div>
        <p className="text-center text-xs text-ink-400">© TasteOS · Your data stays in your account.</p>
      </div>
      <div className="relative hidden p-4 lg:block">
        <div className="relative h-full overflow-hidden rounded-[2rem]">
          {failed ? (
            <div className="h-full bg-gradient-to-br from-honey-200 via-cream-200 to-sage-200" />
          ) : (
            <img src={photo.image} alt="" onError={() => setFailed(true)} className="h-full w-full object-cover" />
          )}
          <div className="absolute inset-0 bg-gradient-to-t from-ink-900/80 via-ink-900/10 to-transparent" />
          <figure className="absolute inset-x-10 bottom-10 text-cream-50">
            <Quote className="h-8 w-8 text-honey-300" />
            <blockquote className="mt-3 font-display text-3xl leading-snug">
              “{quote}”
            </blockquote>
            <figcaption className="mt-4 text-sm text-cream-200">{photo.name} · ready in {photo.minutes} min</figcaption>
          </figure>
        </div>
      </div>
    </div>
  )
}

function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  return (
    <label className="block">
      <span className="label">{label}</span>
      {children}
      {hint && <span className="mt-1.5 block text-xs text-ink-400">{hint}</span>}
    </label>
  )
}

function PasswordInput(props: React.InputHTMLAttributes<HTMLInputElement>) {
  const [show, setShow] = useState(false)
  return (
    <div className="relative">
      <input {...props} type={show ? 'text' : 'password'} className="input pr-12" />
      <button type="button" onClick={() => setShow((s) => !s)} aria-label={show ? 'Hide password' : 'Show password'}
        className="absolute right-3 top-1/2 -translate-y-1/2 rounded-full p-1.5 text-ink-400 hover:bg-cream-200 hover:text-ink-700">
        {show ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
      </button>
    </div>
  )
}

function strength(pw: string): { label: string; pct: number; tone: string } {
  let s = 0
  if (pw.length >= 8) s++
  if (pw.length >= 12) s++
  if (/[A-Z]/.test(pw) && /[a-z]/.test(pw)) s++
  if (/\d/.test(pw)) s++
  if (/[^A-Za-z0-9]/.test(pw)) s++
  if (pw.length < 8) return { label: 'Too short', pct: 15, tone: 'bg-red-400' }
  if (s <= 2) return { label: 'Okay', pct: 45, tone: 'bg-honey-400' }
  if (s <= 3) return { label: 'Good', pct: 70, tone: 'bg-sage-500' }
  return { label: 'Strong', pct: 100, tone: 'bg-sage-600' }
}

function DemoRow() {
  const { signIn } = useSession()
  const nav = useNavigate()
  const [personas, setPersonas] = useState<User[]>([])
  useEffect(() => { api.personas().then(setPersonas).catch(() => {}) }, [])
  if (!personas.length) return null
  return (
    <div className="mt-8">
      <div className="flex items-center gap-3 text-xs font-semibold uppercase tracking-widest text-ink-400">
        <span className="h-px flex-1 bg-cream-300" /> or explore a demo account <span className="h-px flex-1 bg-cream-300" />
      </div>
      <div className="mt-4 grid grid-cols-3 gap-2">
        {personas.map((p) => (
          <button key={p.id} data-testid={`persona-${p.username}`}
            onClick={async () => { signIn(await api.demo(p.username)); nav('/home') }}
            className="flex flex-col items-center gap-1.5 rounded-2xl border border-cream-300 bg-cream-50 px-2 py-3 text-sm font-semibold transition hover:border-honey-300 hover:shadow-soft">
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-ink-900 font-display text-honey-300">{p.display_name[0]}</span>
            {p.display_name}
          </button>
        ))}
      </div>
    </div>
  )
}

function useAuthSubmit() {
  const { signIn } = useSession()
  const nav = useNavigate()
  const location = useLocation() as { state?: { from?: string } }
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const run = async (fn: () => Promise<AuthResponse>) => {
    setBusy(true)
    setError(null)
    try {
      const auth = await fn()
      signIn(auth)
      nav(auth.user.onboarded ? location.state?.from ?? '/home' : '/onboarding', { replace: true })
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return { error, busy, run }
}

export function Login() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const { error, busy, run } = useAuthSubmit()
  return (
    <AuthShell title="Welcome back" subtitle="Log in to see what's cooking for you today." photo={SHOWCASE.login} quote="It turned my half-empty fridge into shakshuka on a Tuesday night.">
      <form className="space-y-5" onSubmit={(e) => { e.preventDefault(); run(() => api.login(email, password)) }}>
        <Field label="Email">
          <input className="input" type="email" autoComplete="email" required value={email}
            onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" data-testid="email" />
        </Field>
        <Field label="Password">
          <PasswordInput autoComplete="current-password" required value={password}
            onChange={(e) => setPassword(e.target.value)} placeholder="Your password" data-testid="password" />
        </Field>
        {error && <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700" role="alert">{error}</p>}
        <Button type="submit" size="lg" className="w-full" loading={busy} data-testid="submit">
          Log in <ArrowRight className="h-4 w-4" />
        </Button>
      </form>
      <p className="mt-6 text-center text-sm text-ink-500">
        New to TasteOS? <Link to="/signup" className="font-semibold text-honey-700 hover:underline">Create an account</Link>
      </p>
      <DemoRow />
    </AuthShell>
  )
}

export function Signup() {
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [agree, setAgree] = useState(false)
  const { error, busy, run } = useAuthSubmit()
  const st = strength(password)
  return (
    <AuthShell title="Create your account" subtitle="Personal recommendations in under a minute." photo={SHOWCASE.signup} quote="Finally, a recipe app that remembers I can't eat gluten.">
      <form className="space-y-5" onSubmit={(e) => { e.preventDefault(); run(() => api.signup(name, email, password)) }}>
        <Field label="Your name">
          <input className="input" autoComplete="given-name" required maxLength={80} value={name}
            onChange={(e) => setName(e.target.value)} placeholder="e.g. Sam" data-testid="name" />
        </Field>
        <Field label="Email">
          <input className="input" type="email" autoComplete="email" required value={email}
            onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" data-testid="email" />
        </Field>
        <Field label="Password">
          <PasswordInput autoComplete="new-password" required minLength={8} maxLength={128} value={password}
            onChange={(e) => setPassword(e.target.value)} placeholder="At least 8 characters" data-testid="password" />
          {password && (
            <div className="mt-2 flex items-center gap-3">
              <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-cream-200">
                <div className={`h-full rounded-full transition-all ${st.tone}`} style={{ width: `${st.pct}%` }} />
              </div>
              <span className="w-16 text-right text-xs font-medium text-ink-500">{st.label}</span>
            </div>
          )}
        </Field>
        <label className="flex items-start gap-3 text-sm text-ink-500">
          <input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} required data-testid="agree"
            className="mt-0.5 h-4 w-4 rounded accent-honey-500" />
          I agree that my ratings are used to improve TasteOS recommendations.
        </label>
        {error && <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700" role="alert">{error}</p>}
        <Button type="submit" size="lg" className="w-full" loading={busy} disabled={!agree || password.length < 8} data-testid="submit">
          Create account <ArrowRight className="h-4 w-4" />
        </Button>
      </form>
      <p className="mt-6 text-center text-sm text-ink-500">
        Already have an account? <Link to="/login" className="font-semibold text-honey-700 hover:underline">Log in</Link>
      </p>
    </AuthShell>
  )
}
