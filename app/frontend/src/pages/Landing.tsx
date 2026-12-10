import { ArrowRight, Check, ChefHat, Clock, Heart, Leaf, ShieldCheck, ShoppingBasket, Sparkles, Star, WandSparkles } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { SHOWCASE } from '../brand'
import { Button, Logo } from '../components/ui'
import { useSession } from '../session'
import type { User } from '../types'

const FEATURES = [
  { icon: ChefHat, title: 'Learns your taste', body: 'Every rating, save and skip makes your next recommendations better.' },
  { icon: ShieldCheck, title: 'Safe for how you eat', body: 'Vegan, gluten-free, halal or allergic to nuts? Unsafe recipes never show up.' },
  { icon: ShoppingBasket, title: 'Cooks with your pantry', body: 'Recipes are ranked by what you already have, so you shop less.' },
  { icon: WandSparkles, title: 'Rewrites any recipe', body: 'Make any recipe vegan or gluten-free, or swap what\'s missing, with a clear before-and-after.' },
]

const STEPS = [
  { n: '01', title: 'Tell us how you eat', body: 'Diet, allergies and the cuisines you love. It takes 30 seconds.' },
  { n: '02', title: 'Add what\'s in your kitchen', body: 'A few staples are enough to get started.' },
  { n: '03', title: 'Cook, rate, repeat', body: 'Your feedback retrains the model, so TasteOS keeps getting better.' },
]

const PERSONA_NOTE: Record<string, string> = { vegan_vera: 'Vegan', gf_gabe: 'Gluten-free', omni_omar: 'Halal' }

export default function Landing() {
  const nav = useNavigate()
  const { signIn } = useSession()
  const [personas, setPersonas] = useState<User[]>([])
  const [total, setTotal] = useState<number | null>(null)
  const [busy, setBusy] = useState<string | null>(null)
  const [heroFailed, setHeroFailed] = useState(false)

  useEffect(() => {
    api.personas().then(setPersonas).catch(() => {})
    api.recipes({ limit: 1 }).then((r) => setTotal(r.total)).catch(() => {})
  }, [])

  const tryDemo = async (username: string) => {
    setBusy(username)
    try {
      signIn(await api.demo(username))
      nav('/home')
    } finally {
      setBusy(null)
    }
  }

  return (
    <div className="overflow-x-hidden">
      {/* nav */}
      <header className="mx-auto flex h-20 max-w-6xl items-center gap-8 px-5">
        <Logo />
        <nav className="hidden gap-6 text-sm font-medium text-ink-500 md:flex">
          <a href="#features" className="hover:text-ink-900">Features</a>
          <a href="#how" className="hover:text-ink-900">How it works</a>
          <a href="#demo" className="hover:text-ink-900">Try a demo</a>
        </nav>
        <div className="ml-auto flex items-center gap-2">
          <Link to="/login" className="rounded-full px-4 py-2 text-sm font-semibold text-ink-700 hover:bg-cream-200">Log in</Link>
          <Link to="/signup" className="rounded-full bg-ink-900 px-5 py-2.5 text-sm font-semibold text-cream-50 hover:bg-ink-700">
            Get started
          </Link>
        </div>
      </header>

      {/* hero */}
      <section className="mx-auto grid max-w-6xl items-center gap-12 px-5 pb-20 pt-8 lg:grid-cols-[1.1fr_1fr] lg:pt-14">
        <div className="animate-fade-up">
          <span className="inline-flex items-center gap-2 rounded-full border border-honey-200 bg-honey-50 px-3 py-1.5 text-xs font-semibold text-honey-700">
            <Sparkles className="h-3.5 w-3.5" /> Personalised recipe AI
          </span>
          <h1 className="mt-6 text-5xl font-semibold leading-[1.05] sm:text-6xl lg:text-7xl">
            Let's cook<br />something <span className="italic text-honey-500">good.</span>
          </h1>
          <p className="mt-6 max-w-lg text-lg leading-relaxed text-ink-500">
            Recipes chosen for your taste, safe for your diet, and made with what's already in your kitchen.
            Don't have something? We'll rewrite the recipe for you.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Button size="lg" onClick={() => nav('/signup')} data-testid="hero-signup">
              Start cooking, it's free <ArrowRight className="h-4 w-4" />
            </Button>
            <Button size="lg" variant="secondary" onClick={() => document.getElementById('demo')?.scrollIntoView({ behavior: 'smooth' })}>
              Try a demo
            </Button>
          </div>
          <div className="mt-10 flex flex-wrap items-center gap-x-6 gap-y-2 text-sm text-ink-500">
            <span className="inline-flex items-center gap-1.5"><Leaf className="h-4 w-4 text-sage-500" /> 6 diets</span>
            <span className="inline-flex items-center gap-1.5"><ShieldCheck className="h-4 w-4 text-sage-500" /> 9 allergens filtered</span>
            <span className="inline-flex items-center gap-1.5"><Star className="h-4 w-4 fill-honey-400 text-honey-400" /> Learns from every rating</span>
          </div>
        </div>

        {/* product preview: what a recommendation looks like in the app */}
        <div className="relative animate-fade-up [animation-delay:120ms]">
          <div className="absolute -right-10 -top-10 h-72 w-72 rounded-full bg-honey-200/50 blur-3xl" aria-hidden />
          <div className="absolute -bottom-10 -left-8 h-64 w-64 rounded-full bg-sage-100 blur-3xl" aria-hidden />
          <div className="card relative mx-auto max-w-md p-4" aria-label="Example recommendation">
            <div className="relative">
              {heroFailed ? (
                <div className="aspect-[4/3] w-full rounded-[1.4rem] bg-gradient-to-br from-honey-200 via-cream-200 to-sage-200" />
              ) : (
                <img src={SHOWCASE.hero.image} alt={SHOWCASE.hero.name} onError={() => setHeroFailed(true)}
                  className="aspect-[4/3] w-full rounded-[1.4rem] object-cover" />
              )}
              <span className="absolute left-4 top-4 inline-flex items-center gap-1.5 rounded-full bg-cream-50/90 px-3 py-1.5 text-xs font-semibold backdrop-blur">
                <Sparkles className="h-3.5 w-3.5 text-honey-600" /> Top pick for you
              </span>
              <span className="absolute right-4 top-4 flex h-10 w-10 items-center justify-center rounded-full bg-cream-50/90 backdrop-blur">
                <Heart className="h-4 w-4 fill-honey-500 text-honey-500" />
              </span>
            </div>
            <div className="px-2 pb-2 pt-5">
              <p className="eyebrow">Italian · Main</p>
              <h3 className="mt-1 text-2xl font-semibold">{SHOWCASE.hero.name}</h3>
              <p className="mt-2 flex items-center gap-3 text-sm text-ink-500">
                <span className="inline-flex items-center gap-1"><Clock className="h-4 w-4" />{SHOWCASE.hero.minutes} min</span>
                <span className="inline-flex items-center gap-1"><Star className="h-4 w-4 fill-honey-400 text-honey-400" />4.8</span>
              </p>
              <ul className="mt-4 space-y-1.5 text-sm text-ink-700">
                {['Matches 6 of 7 ingredients in your pantry', 'Fits your vegetarian diet', 'You like Italian food'].map((r) => (
                  <li key={r} className="flex items-center gap-2"><Check className="h-4 w-4 text-sage-600" />{r}</li>
                ))}
              </ul>
            </div>
            <div className="absolute -left-6 top-24 hidden rounded-2xl border border-cream-200 bg-cream-50 px-4 py-3 shadow-lift sm:block">
              <p className="text-xs text-ink-500">Pantry match</p>
              <p className="font-display text-xl font-semibold text-sage-600">6 / 7</p>
            </div>
            <div className="absolute -right-8 top-[42%] hidden max-w-[13rem] rounded-2xl border border-cream-200 bg-cream-50 px-4 py-3 shadow-lift sm:block">
              <p className="flex items-center gap-2 text-sm font-semibold"><WandSparkles className="h-4 w-4 text-honey-600" /> Made gluten-free</p>
              <p className="mt-1 text-xs text-ink-500"><span className="line-through">penne</span> → gluten-free penne · safety check passed</p>
            </div>
          </div>
        </div>
      </section>

      {/* numbers band */}
      <section className="border-y border-cream-200 bg-cream-50">
        <dl className="mx-auto grid max-w-6xl grid-cols-2 gap-6 px-5 py-8 text-center sm:grid-cols-4">
          {[
            [total != null ? total.toLocaleString() : '—', 'recipes to choose from'],
            ['6', 'diets supported'],
            ['9', 'allergens filtered'],
            ['Every', 'rating retrains the model'],
          ].map(([n, label]) => (
            <div key={label}>
              <dt className="sr-only">{label}</dt>
              <dd className="font-display text-3xl font-semibold text-ink-900">{n}</dd>
              <dd className="mt-1 text-sm text-ink-500">{label}</dd>
            </div>
          ))}
        </dl>
      </section>

      {/* features */}
      <section id="features" className="mx-auto max-w-6xl scroll-mt-10 px-5 py-24">
        <p className="eyebrow">Why TasteOS</p>
        <h2 className="mt-3 max-w-2xl text-4xl font-semibold sm:text-5xl">A recipe app that actually knows you.</h2>
        <div className="mt-12 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {FEATURES.map(({ icon: Icon, title, body }) => (
            <div key={title} className="card p-6 transition hover:-translate-y-1 hover:shadow-lift">
              <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-honey-100 text-honey-700">
                <Icon className="h-6 w-6" strokeWidth={1.75} />
              </span>
              <h3 className="mt-5 text-xl font-semibold">{title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-ink-500">{body}</p>
            </div>
          ))}
        </div>
      </section>

      {/* how it works */}
      <section id="how" className="scroll-mt-10 bg-ink-900 py-24 text-cream-50">
        <div className="mx-auto max-w-6xl px-5">
          <p className="eyebrow text-honey-300">How it works</p>
          <h2 className="mt-3 text-4xl font-semibold sm:text-5xl">From "what's for dinner?" to dinner.</h2>
          <div className="mt-14 grid gap-10 md:grid-cols-3">
            {STEPS.map((s) => (
              <div key={s.n} className="border-t border-cream-50/15 pt-6">
                <p className="font-display text-5xl text-honey-400">{s.n}</p>
                <h3 className="mt-4 text-2xl font-semibold">{s.title}</h3>
                <p className="mt-2 text-cream-300">{s.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* demo personas */}
      <section id="demo" className="mx-auto max-w-6xl scroll-mt-10 px-5 py-24">
        <div className="card overflow-hidden p-8 sm:p-12">
          <div className="grid items-center gap-10 lg:grid-cols-[1fr_1.3fr]">
            <div>
              <p className="eyebrow">No sign-up needed</p>
              <h2 className="mt-3 text-4xl font-semibold">Try it as one of our cooks</h2>
              <p className="mt-3 text-ink-500">Each demo account has its own diet, pantry and rating history, so you can see how personal the feed gets.</p>
            </div>
            <div className="grid gap-3 sm:grid-cols-3">
              {personas.map((p) => (
                <button key={p.id} onClick={() => tryDemo(p.username)} disabled={!!busy} data-testid={`persona-${p.username}`}
                  className="group rounded-3xl border border-cream-200 bg-cream-100 p-5 text-left transition hover:-translate-y-1 hover:border-honey-300 hover:shadow-lift disabled:opacity-60">
                  <span className="flex h-12 w-12 items-center justify-center rounded-full bg-ink-900 font-display text-xl text-honey-300">
                    {p.display_name[0]}
                  </span>
                  <p className="mt-4 font-display text-lg font-semibold">{p.display_name}</p>
                  <p className="text-xs font-semibold text-sage-600">{PERSONA_NOTE[p.username] ?? 'Demo'}</p>
                  <p className="mt-2 text-sm leading-snug text-ink-500">{p.persona_blurb}</p>
                  <p className="mt-4 inline-flex items-center gap-1 text-sm font-semibold text-honey-700 group-hover:gap-2 transition-all">
                    {busy === p.username ? 'Opening…' : 'Cook as ' + p.display_name} <ArrowRight className="h-4 w-4" />
                  </p>
                </button>
              ))}
            </div>
          </div>
        </div>
      </section>

      <footer className="border-t border-cream-200">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-8 text-sm text-ink-500">
          <Logo className="text-xl" />
          <p>An end-to-end MLOps project · Recipe data: Food.com · Photos: TheMealDB, TheCocktailDB, Wikimedia Commons (representative of each dish type)</p>
        </div>
      </footer>
    </div>
  )
}
