import { ArrowRight, ChefHat, RefreshCw, Search, ShoppingBasket, SlidersHorizontal, Sparkles } from 'lucide-react'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, track } from '../api'
import { RecipeRow } from '../components/RecipeCard'
import { Chip, Empty, ErrorBox, greeting, HeartButton, pretty, RecipeImage, RecipeMeta, Spinner } from '../components/ui'
import { useSession } from '../session'
import type { RecommendationItem, RecommendResponse } from '../types'

export default function Home() {
  const { user } = useSession()
  const nav = useNavigate()
  const [data, setData] = useState<RecommendResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [cuisine, setCuisine] = useState<string | null>(null)
  const [q, setQ] = useState('')

  const load = useCallback(() => {
    if (!user) return
    setLoading(true)
    setError(null)
    api.recommend(user.id, 16).then(setData, (e) => setError(e.message)).finally(() => setLoading(false))
  }, [user])
  useEffect(load, [load])

  const items = data?.items ?? []
  // Hero carousel: the best-ranked picks, preferring ones with a photo.
  const featured = useMemo(() => {
    const top = items.slice(0, 8)
    return [...top.filter((i) => i.recipe.image_url), ...top.filter((i) => !i.recipe.image_url)].slice(0, 4)
  }, [items])
  const featuredIds = new Set(featured.map((f) => f.recipe.recipe_id))
  const cuisines = useMemo(() => [...new Set(items.map((i) => i.recipe.cuisine).filter(Boolean))] as string[], [items])
  const list = items.filter((i) => !featuredIds.has(i.recipe.recipe_id)).filter((i) => !cuisine || i.recipe.cuisine === cuisine)

  if (!user) return null

  const open = (recipeId: number) => {
    if (data) track({ user_id: user.id, recipe_id: recipeId, event_type: 'click', request_id: data.request_id })
    nav(`/recipes/${recipeId}`, { state: { requestId: data?.request_id } })
  }
  const skip = (recipeId: number) => {
    if (!data) return
    track({ user_id: user.id, recipe_id: recipeId, event_type: 'skip', request_id: data.request_id })
    setData({ ...data, items: data.items.filter((i) => i.recipe.recipe_id !== recipeId) })
  }

  return (
    <div className="space-y-12">
      {/* greeting + search */}
      <section className="animate-fade-up">
        <p className="text-ink-500">{greeting()}, {user.display_name}</p>
        <h1 className="mt-1 text-4xl font-semibold leading-tight sm:text-5xl">
          Let's cook something <span className="italic text-honey-500">good.</span>
        </h1>
        <form onSubmit={(e) => { e.preventDefault(); nav(`/explore?q=${encodeURIComponent(q)}`) }}
          className="mt-6 flex items-center gap-2 rounded-full border border-cream-200 bg-cream-50 p-2 pl-5 shadow-soft focus-within:border-honey-300">
          <Search className="h-5 w-5 text-ink-400" />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search recipes or ingredients…" aria-label="Search recipes"
            className="flex-1 bg-transparent py-2 outline-none placeholder:text-ink-400" />
          <Link to="/explore" aria-label="Filters" className="flex h-10 w-10 items-center justify-center rounded-full hover:bg-cream-200">
            <SlidersHorizontal className="h-5 w-5 text-ink-700" />
          </Link>
        </form>
      </section>

      {error && <ErrorBox error={error} onRetry={load} />}
      {loading && !data && <Spinner label="Finding recipes you'll love…" />}

      {data && items.length === 0 && (
        <Empty icon={<ChefHat className="h-6 w-6" />} title="Nothing matches just yet">
          Add a few ingredients to your <Link className="font-semibold text-honey-700 underline" to="/pantry">pantry</Link> or
          adjust your <Link className="font-semibold text-honey-700 underline" to="/profile">preferences</Link>.
        </Empty>
      )}

      {featured.length > 0 && <Featured items={featured} onOpen={open} />}

      {list.length > 0 || cuisine ? (
        <section>
          <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 className="text-3xl font-semibold">Picked for you</h2>
              <p className="mt-1 text-sm text-ink-500">Ranked by your taste, diet and what's in your pantry.</p>
            </div>
            <button onClick={load} disabled={loading}
              className="inline-flex items-center gap-1.5 rounded-full px-3 py-2 text-sm font-semibold text-ink-500 hover:bg-cream-200 hover:text-ink-900">
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} /> Refresh
            </button>
          </div>
          {cuisines.length > 1 && (
            <div className="-mx-5 mb-5 flex gap-2 overflow-x-auto px-5 pb-1 [scrollbar-width:none]">
              <Chip on={!cuisine} onClick={() => setCuisine(null)}>All</Chip>
              {cuisines.map((c) => <Chip key={c} on={cuisine === c} onClick={() => setCuisine(cuisine === c ? null : c)}>{pretty(c)}</Chip>)}
            </div>
          )}
          <div className={`grid gap-4 lg:grid-cols-2 ${loading ? 'opacity-60' : ''}`} data-testid="feed">
            {list.map((item) => (
              <RecipeRow key={item.recipe.recipe_id} item={item} onOpen={() => open(item.recipe.recipe_id)}
                onSkip={() => skip(item.recipe.recipe_id)} />
            ))}
          </div>
          {list.length === 0 && <p className="text-sm text-ink-500">No more {cuisine && pretty(cuisine)} picks right now.</p>}
        </section>
      ) : null}

      {data && items.length > 0 && (
        <section className="card flex flex-col items-start gap-4 bg-sage-50 p-6 sm:flex-row sm:items-center">
          <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-sage-100 text-sage-600">
            <ShoppingBasket className="h-6 w-6" />
          </span>
          <div className="flex-1">
            <p className="font-display text-lg font-semibold">Better picks start in your kitchen</p>
            <p className="text-sm text-ink-500">Keep your pantry up to date and we'll prioritise recipes you can make right now.</p>
          </div>
          <Link to="/pantry" className="inline-flex items-center gap-1 rounded-full bg-ink-900 px-5 py-2.5 text-sm font-semibold text-cream-50">
            Update pantry <ArrowRight className="h-4 w-4" />
          </Link>
        </section>
      )}

      {data && <p className="text-center text-xs text-ink-400" data-testid="model-version">Recommendations by {data.model_version}</p>}
    </div>
  )
}

function Featured({ items, onOpen }: { items: RecommendationItem[]; onOpen: (id: number) => void }) {
  const [i, setI] = useState(0)
  useEffect(() => {
    const t = setInterval(() => setI((x) => (x + 1) % items.length), 6000)
    return () => clearInterval(t)
  }, [items.length])
  const it = items[Math.min(i, items.length - 1)]
  const pm = it.pantry_match
  return (
    <section aria-label="Top pick" className="card overflow-hidden p-3 sm:p-4">
      <div className="grid gap-5 md:grid-cols-[1.3fr_1fr] md:items-center">
        <button onClick={() => onOpen(it.recipe.recipe_id)} className="relative block overflow-hidden rounded-[1.4rem]" aria-label={`Open ${it.recipe.name}`}>
          <RecipeImage key={it.recipe.recipe_id} recipe={it.recipe} size="full" rounded="" className="aspect-[16/10] w-full animate-fade-up transition duration-500 hover:scale-[1.02]" />
          <span className="absolute left-4 top-4 inline-flex items-center gap-1.5 rounded-full bg-cream-50/90 px-3 py-1.5 text-xs font-semibold backdrop-blur">
            <Sparkles className="h-3.5 w-3.5 text-honey-600" /> Top pick for you
          </span>
        </button>
        <div className="px-2 pb-3 md:px-4 md:pb-0">
          <p className="eyebrow">{it.recipe.cuisine ? pretty(it.recipe.cuisine) : 'Recipe'}</p>
          <div className="mt-2 flex items-start justify-between gap-3">
            <h2 className="text-3xl font-semibold leading-tight">{it.recipe.name}</h2>
            <HeartButton recipeId={it.recipe.recipe_id} className="h-12 w-12" />
          </div>
          <RecipeMeta recipe={it.recipe} className="mt-2" />
          {it.recipe.description && (
            <p className="mt-3 line-clamp-3 text-sm leading-relaxed text-ink-500">{it.recipe.description}</p>
          )}
          <ul className="mt-4 space-y-1.5 text-sm">
            {it.reasons.slice(0, 3).map((r) => (
              <li key={r} className="flex items-center gap-2 text-ink-700">
                <span className="h-1.5 w-1.5 rounded-full bg-sage-500" />{r}
              </li>
            ))}
          </ul>
          <div className="mt-5 flex items-center gap-4">
            <button onClick={() => onOpen(it.recipe.recipe_id)}
              className="inline-flex items-center gap-2 rounded-full bg-honey-400 px-5 py-2.5 text-sm font-semibold shadow-soft hover:bg-honey-300">
              Cook this <ArrowRight className="h-4 w-4" />
            </button>
            <span className="text-sm text-ink-500">{pm.missing.length === 0 ? 'You have everything' : `${pm.missing.length} to buy`}</span>
          </div>
          <div className="mt-6 flex gap-1.5" role="tablist">
            {items.map((x, n) => (
              <button key={x.recipe.recipe_id} role="tab" aria-selected={n === i} aria-label={`Show ${x.recipe.name}`} onClick={() => setI(n)}
                className={`h-2 rounded-full transition-all ${n === i ? 'w-7 bg-honey-400' : 'w-2 bg-cream-300 hover:bg-cream-400'}`} />
            ))}
          </div>
        </div>
      </div>
    </section>
  )
}
