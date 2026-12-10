import { ArrowLeftRight, ArrowRight, Check, Clock, Leaf, RefreshCw, ShieldCheck, ShoppingBasket, Star } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { SHOWCASE } from '../brand'
import { Button, Logo, pretty, RecipeImage } from '../components/ui'
import { useSession } from '../session'
import type { RecipeSummary, User } from '../types'

const FEATURES = [
  { icon: ShieldCheck, title: 'Safe for your diet', body: 'Vegan, gluten-free, halal or a nut allergy: recipes that break your rules are never shown.' },
  { icon: ShoppingBasket, title: 'Uses your pantry', body: 'Recipes are ranked by how much of them you can already make, so you shop less.' },
  { icon: ArrowLeftRight, title: 'Rewrites recipes', body: 'Make any dish vegan or gluten-free, or swap what you are missing, with every change listed.' },
  { icon: RefreshCw, title: 'Learns from ratings', body: 'Every rating feeds the next version of the model, so the feed keeps getting more personal.' },
]

const PERSONA_NOTE: Record<string, string> = { vegan_vera: 'Vegan', gf_gabe: 'Gluten-free', omni_omar: 'Halal' }

export default function Landing() {
  const nav = useNavigate()
  const { signIn } = useSession()
  const [personas, setPersonas] = useState<User[]>([])
  const [popular, setPopular] = useState<RecipeSummary[]>([])
  const [total, setTotal] = useState<number | null>(null)
  const [busy, setBusy] = useState<string | null>(null)
  const [heroFailed, setHeroFailed] = useState(false)

  useEffect(() => {
    api.personas().then(setPersonas).catch(() => {})
    api.recipes({ limit: 1 }).then((r) => setTotal(r.total)).catch(() => {})
    api.recipes({ limit: 60, course: 'main-dish' })
      .then((r) => {
        setPopular(r.items.filter((x) => x.image_url).sort((a, b) => (b.n_ratings ?? 0) - (a.n_ratings ?? 0)).slice(0, 4))
      })
      .catch(() => {})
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
      <header className="border-b border-cream-300/70 bg-cream-50">
        <div className="mx-auto flex h-16 max-w-6xl items-center gap-8 px-5">
          <Logo />
          <nav className="hidden gap-6 text-sm font-medium text-ink-500 md:flex">
            <a href="#recipes" className="hover:text-ink-900">Recipes</a>
            <a href="#how" className="hover:text-ink-900">How it works</a>
            <a href="#demo" className="hover:text-ink-900">Demo accounts</a>
          </nav>
          <div className="ml-auto flex items-center gap-2">
            <Link to="/login" className="rounded-lg px-4 py-2 text-sm font-semibold text-ink-700 hover:bg-cream-200">Log in</Link>
            <Link to="/signup" className="rounded-lg bg-forest-600 px-4 py-2 text-sm font-semibold text-cream-50 hover:bg-forest-700">
              Sign up
            </Link>
          </div>
        </div>
      </header>

      {/* hero: text on deep green, photo filling the right half */}
      <section className="grid bg-forest-900 lg:min-h-[34rem] lg:grid-cols-2">
        <div className="order-2 flex items-center px-5 py-16 sm:py-20 lg:order-1 lg:justify-end lg:py-24 lg:pr-16">
          <div className="max-w-xl text-cream-50">
            <p className="text-sm font-semibold uppercase tracking-[0.14em] text-forest-200">Recipe recommendations</p>
            <h1 className="mt-4 text-5xl font-bold leading-[1.05] sm:text-6xl">Cook something good tonight.</h1>
            <p className="mt-5 text-lg leading-relaxed text-cream-200">
              TasteOS picks recipes for your taste and diet, ranks them by what is already in your kitchen,
              and rewrites any recipe that doesn't quite fit.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Button size="lg" onClick={() => nav('/signup')} data-testid="hero-signup"
                className="!bg-cream-50 !text-forest-800 hover:!bg-cream-200">
                Create a free account <ArrowRight className="h-4 w-4" />
              </Button>
              <Button size="lg" variant="ghost" className="border border-cream-50/40 !text-cream-50 hover:!bg-cream-50/10"
                onClick={() => document.getElementById('demo')?.scrollIntoView({ behavior: 'smooth' })}>
                Try a demo account
              </Button>
            </div>
          </div>
        </div>
        <div className="relative order-1 h-72 sm:h-96 lg:order-2 lg:h-auto">
          {heroFailed ? (
            <div className="absolute inset-0 bg-forest-700" />
          ) : (
            <img src={SHOWCASE.hero.image} alt={SHOWCASE.hero.name} onError={() => setHeroFailed(true)}
              className="absolute inset-0 h-full w-full object-cover" />
          )}
          <p className="absolute bottom-3 right-4 rounded bg-forest-900/60 px-2 py-0.5 text-xs text-cream-50">{SHOWCASE.hero.name}</p>
        </div>
      </section>

      {/* features: plain columns, no icon tiles */}
      <section className="border-b border-cream-300/70 bg-cream-50">
        <div className="mx-auto grid max-w-6xl gap-8 px-5 py-12 sm:grid-cols-2 lg:grid-cols-4">
          {FEATURES.map(({ icon: Icon, title, body }) => (
            <div key={title}>
              <h2 className="flex items-center gap-2 text-base font-bold">
                <Icon className="h-5 w-5 text-forest-600" strokeWidth={2} /> {title}
              </h2>
              <p className="mt-2 text-sm leading-relaxed text-ink-500">{body}</p>
            </div>
          ))}
        </div>
      </section>

      {/* real recipes from the catalogue */}
      <section id="recipes" className="mx-auto max-w-6xl scroll-mt-10 px-5 py-20">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h2 className="text-3xl font-bold sm:text-4xl">Popular main dishes</h2>
            <p className="mt-2 text-ink-500">
              From {total != null ? `${total.toLocaleString()} recipes` : 'our recipe catalogue'}, filtered for your diet once you sign up.
            </p>
          </div>
          <Link to="/signup" className="inline-flex items-center gap-1 text-sm font-semibold text-forest-700 hover:underline">
            See your recommendations <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
        <div className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {popular.map((r) => (
            <Link key={r.recipe_id} to="/signup" className="group">
              <RecipeImage recipe={r} rounded="rounded-lg" className="aspect-[4/3] w-full transition group-hover:opacity-90" />
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-forest-600">
                {[r.cuisine, r.course].filter(Boolean).map((x) => pretty(x as string)).join(' · ')}
              </p>
              <h3 className="mt-1 text-lg font-bold leading-snug group-hover:underline">{r.name}</h3>
              <p className="mt-1 flex items-center gap-3 text-sm text-ink-500">
                {r.minutes != null && <span className="inline-flex items-center gap-1"><Clock className="h-4 w-4" />{r.minutes} min</span>}
                {r.avg_rating != null && (
                  <span className="inline-flex items-center gap-1"><Star className="h-4 w-4 fill-amber-400 text-amber-400" />{r.avg_rating.toFixed(1)}</span>
                )}
              </p>
            </Link>
          ))}
        </div>
      </section>

      {/* how it works: steps + what a recommendation looks like */}
      <section id="how" className="scroll-mt-10 border-y border-cream-300/70 bg-cream-50">
        <div className="mx-auto grid max-w-6xl items-center gap-14 px-5 py-20 lg:grid-cols-2">
          <div>
            <h2 className="text-3xl font-bold sm:text-4xl">Every pick comes with a reason</h2>
            <ol className="mt-8 space-y-6">
              {[
                ['Set your diet and allergies', 'Choose from 6 diets and 9 allergens. Recipes that break them are removed before ranking.'],
                ['Add what is in your kitchen', 'A few staples are enough. Recipes you can already make move up the list.'],
                ['Cook, rate and adapt', 'Rate what you cooked and rewrite any recipe for a diet or a missing ingredient.'],
              ].map(([title, body], i) => (
                <li key={title} className="flex gap-4">
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border-2 border-forest-600 text-sm font-bold text-forest-700">
                    {i + 1}
                  </span>
                  <div>
                    <h3 className="text-lg font-bold">{title}</h3>
                    <p className="mt-1 text-ink-500">{body}</p>
                  </div>
                </li>
              ))}
            </ol>
          </div>

          <figure className="rounded-xl border border-cream-300 bg-cream-100 p-5" aria-label="Example recommendation">
            <div className="flex gap-4">
              {heroFailed ? (
                <div className="h-28 w-36 shrink-0 rounded-lg bg-forest-200" />
              ) : (
                <img src={SHOWCASE.hero.image} alt={SHOWCASE.hero.name} className="h-28 w-36 shrink-0 rounded-lg object-cover" />
              )}
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.12em] text-forest-600">Recommended for you</p>
                <p className="mt-1 text-xl font-bold">{SHOWCASE.hero.name}</p>
                <p className="mt-1 flex items-center gap-3 text-sm text-ink-500">
                  <span className="inline-flex items-center gap-1"><Clock className="h-4 w-4" />{SHOWCASE.hero.minutes} min</span>
                  <span className="inline-flex items-center gap-1"><Star className="h-4 w-4 fill-amber-400 text-amber-400" />4.8</span>
                </p>
              </div>
            </div>
            <ul className="mt-5 space-y-2 border-t border-cream-300 pt-4 text-sm text-ink-700">
              {['Matches 6 of 7 ingredients in your pantry', 'Fits your vegetarian diet', 'You like Italian food'].map((r) => (
                <li key={r} className="flex items-center gap-2"><Check className="h-4 w-4 text-forest-600" />{r}</li>
              ))}
            </ul>
            <div className="mt-4 rounded-lg bg-cream-50 px-4 py-3 text-sm">
              <p className="flex items-center gap-2 font-semibold"><ArrowLeftRight className="h-4 w-4 text-forest-600" /> Gluten-free version</p>
              <p className="mt-1 text-ink-500"><span className="line-through">penne</span> → gluten-free penne · safety check passed</p>
            </div>
          </figure>
        </div>
      </section>

      {/* demo accounts */}
      <section id="demo" className="mx-auto max-w-6xl scroll-mt-10 px-5 py-20">
        <h2 className="text-3xl font-bold sm:text-4xl">Try a demo account</h2>
        <p className="mt-2 max-w-2xl text-ink-500">
          Each account has its own diet, pantry and rating history, so you can compare how the feed changes. No sign-up needed.
        </p>
        <div className="mt-8 divide-y divide-cream-300 rounded-xl border border-cream-300 bg-cream-50">
          {personas.map((p) => (
            <div key={p.id} className="flex flex-wrap items-center gap-4 px-5 py-4">
              <span className="flex h-11 w-11 items-center justify-center rounded-full bg-forest-600 font-display text-lg font-bold text-cream-50">
                {p.display_name[0]}
              </span>
              <div className="min-w-[8rem]">
                <p className="font-bold">{p.display_name}</p>
                <p className="inline-flex items-center gap-1 text-sm text-forest-700"><Leaf className="h-3.5 w-3.5" />{PERSONA_NOTE[p.username] ?? 'Demo'}</p>
              </div>
              <p className="flex-1 basis-64 text-sm text-ink-500">{p.persona_blurb}</p>
              <Button variant="secondary" size="sm" onClick={() => tryDemo(p.username)} disabled={!!busy} data-testid={`persona-${p.username}`}>
                {busy === p.username ? 'Opening…' : `Sign in as ${p.display_name}`} <ArrowRight className="h-4 w-4" />
              </Button>
            </div>
          ))}
        </div>
      </section>

      <footer className="border-t border-cream-300/70 bg-cream-50">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-8 text-sm text-ink-500">
          <Logo className="text-xl" />
          <p>Recipe data: Food.com · Photos: TheMealDB, TheCocktailDB, Wikimedia Commons (representative of each dish type)</p>
        </div>
      </footer>
    </div>
  )
}
