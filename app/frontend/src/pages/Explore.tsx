import { Search, SearchX, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { RecipeTile } from '../components/RecipeCard'
import { Chip, Empty, ErrorBox, pretty, Spinner } from '../components/ui'
import { useSession } from '../session'
import type { Profile, RecipePage } from '../types'

export default function Explore() {
  const { user, meta } = useSession()
  const [params, setParams] = useSearchParams()
  const q = params.get('q') ?? ''
  const cuisine = params.get('cuisine') ?? ''
  const diets = params.getAll('diet')
  const [text, setText] = useState(q)
  const queryKey = `${q}|${cuisine}|${diets.join(',')}`
  const [data, setData] = useState<RecipePage | null>(null)
  const [profile, setProfile] = useState<Profile | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loadedKey, setLoadedKey] = useState<string | null>(null)

  useEffect(() => { if (user) api.profile(user.id).then(setProfile).catch(() => {}) }, [user])
  useEffect(() => setText(q), [q])
  useEffect(() => {
    setError(null)
    const key = queryKey
    let stale = false // ignore responses from superseded queries
    const t = setTimeout(() => {
      api.recipes({ q, cuisine: cuisine || undefined, diet: diets, limit: 60 })
        .then((d) => { if (!stale) { setData(d); setLoadedKey(key) } }, (e) => !stale && setError(e.message))
    }, 120)
    return () => { stale = true; clearTimeout(t) }
  }, [queryKey]) // eslint-disable-line react-hooks/exhaustive-deps
  // Results are 'busy' until the data on screen belongs to the current query.
  const loading = loadedKey !== queryKey

  const update = (next: { q?: string; cuisine?: string; diet?: string[] }) => {
    const p = new URLSearchParams()
    const nq = next.q ?? q
    const nc = next.cuisine ?? cuisine
    const nd = next.diet ?? diets
    if (nq) p.set('q', nq)
    if (nc) p.set('cuisine', nc)
    nd.forEach((d) => p.append('diet', d))
    setParams(p, { replace: true })
  }
  const filtered = !!(q || cuisine || diets.length)

  return (
    <div>
      <p className="eyebrow">Explore</p>
      <h1 className="mt-2 text-4xl font-semibold sm:text-5xl">Find your next favourite</h1>

      <form onSubmit={(e) => { e.preventDefault(); update({ q: text.trim() }) }}
        className="mt-6 flex items-center gap-2 rounded-full border border-cream-200 bg-cream-50 p-2 pl-5 shadow-soft focus-within:border-honey-300">
        <Search className="h-5 w-5 text-ink-400" />
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Try “curry”, “chickpeas” or “tacos”"
          aria-label="Search recipes" data-testid="explore-search"
          className="flex-1 bg-transparent py-2 outline-none placeholder:text-ink-400" />
        {text && (
          <button type="button" aria-label="Clear search" onClick={() => { setText(''); update({ q: '' }) }}
            className="rounded-full p-2 text-ink-400 hover:bg-cream-200"><X className="h-4 w-4" /></button>
        )}
        <button type="submit" className="rounded-full bg-ink-900 px-5 py-2 text-sm font-semibold text-cream-50">Search</button>
      </form>

      {meta && (
        <div className="mt-6 space-y-3">
          <div className="-mx-5 flex gap-2 overflow-x-auto px-5 pb-1 [scrollbar-width:none]" data-testid="cuisine-filter">
            <Chip on={!cuisine} onClick={() => update({ cuisine: '' })}>All cuisines</Chip>
            {meta.cuisines.map((c) => (
              <Chip key={c} on={cuisine === c} onClick={() => update({ cuisine: cuisine === c ? '' : c })} className="whitespace-nowrap">
                {pretty(c)}
              </Chip>
            ))}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="mr-1 text-sm font-medium text-ink-500">Diet</span>
            {meta.diets.map((d) => {
              const on = diets.includes(d)
              return (
                <button key={d} onClick={() => update({ diet: on ? diets.filter((x) => x !== d) : [...diets, d] })} aria-pressed={on}
                  className={`rounded-full px-3 py-1.5 text-xs font-semibold transition ${on ? 'bg-sage-600 text-cream-50' : 'bg-sage-50 text-sage-700 hover:bg-sage-100'}`}>
                  {pretty(d)}
                </button>
              )
            })}
            {filtered && (
              <button onClick={() => { setText(''); setParams(new URLSearchParams(), { replace: true }) }}
                className="ml-auto text-sm font-semibold text-honey-700 hover:underline">Clear all</button>
            )}
          </div>
        </div>
      )}

      <div className="mt-8" data-testid="explore-results" aria-busy={loading}>
        {error && <ErrorBox error={error} />}
        {!data && !error && <Spinner />}
        {data && (
          <>
            <p className="mb-4 text-sm text-ink-500">{data.total} recipe{data.total === 1 ? '' : 's'}</p>
            {data.items.length === 0 ? (
              <Empty icon={<SearchX className="h-6 w-6" />} title="No recipes found">Try a different search or remove a filter.</Empty>
            ) : (
              <div className={`grid gap-5 transition-opacity sm:grid-cols-2 lg:grid-cols-3 ${loading ? 'opacity-50' : ''}`}>
                {data.items.map((r) => <RecipeTile key={r.recipe_id} recipe={r} profile={profile} />)}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}
