import { Search, SearchX, ShieldCheck, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { RecipeTile } from '../components/RecipeCard'
import { Button, Chip, courseLabel, Empty, ErrorBox, pretty } from '../components/ui'
import { useSession } from '../session'
import type { Profile, RecipePage } from '../types'

const PAGE = 24

export default function Explore() {
  const { user, meta } = useSession()
  const [params, setParams] = useSearchParams()
  const q = params.get('q') ?? ''
  const cuisine = params.get('cuisine') ?? ''
  const course = params.get('course') ?? ''
  const diets = params.getAll('diet')
  const showAll = params.get('all') === '1' // "fits my diet" is on unless the user turns it off
  const [text, setText] = useState(q)
  const [profile, setProfile] = useState<Profile | null>(null)
  const [profileReady, setProfileReady] = useState(!user)
  const [data, setData] = useState<RecipePage | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loadedKey, setLoadedKey] = useState<string | null>(null)
  const [more, setMore] = useState(false)

  useEffect(() => {
    if (!user) return
    api.profile(user.id).then(setProfile, () => setProfile(null)).finally(() => setProfileReady(true))
  }, [user])
  useEffect(() => setText(q), [q])

  const restrictive = !!profile && (profile.diets.length > 0 || profile.allergies.length > 0)
  const fitsMe = restrictive && !showAll
  const allDiets = fitsMe ? [...new Set([...diets, ...profile!.diets])] : diets
  const excluded = fitsMe ? profile!.allergies : []
  const queryKey = `${q}|${cuisine}|${course}|${allDiets.join(',')}|${excluded.join(',')}|${profileReady}`

  useEffect(() => {
    if (!profileReady) return // wait for the profile so the first page is already filtered
    setError(null)
    const key = queryKey
    let stale = false // ignore responses from superseded queries
    const t = setTimeout(() => {
      api
        .recipes({ q, cuisine: cuisine || undefined, course: course || undefined, diet: allDiets, exclude_allergen: excluded, limit: PAGE })
        .then((d) => { if (!stale) { setData(d); setLoadedKey(key) } }, (e) => !stale && setError(e.message))
    }, 120)
    return () => { stale = true; clearTimeout(t) }
  }, [queryKey]) // eslint-disable-line react-hooks/exhaustive-deps
  // Results are 'busy' until the data on screen belongs to the current query.
  const loading = loadedKey !== queryKey

  const loadMore = async () => {
    if (!data) return
    setMore(true)
    try {
      const next = await api.recipes({
        q, cuisine: cuisine || undefined, course: course || undefined, diet: allDiets, exclude_allergen: excluded,
        limit: PAGE, offset: data.items.length,
      })
      setData({ total: next.total, items: [...data.items, ...next.items] })
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setMore(false)
    }
  }

  const update = (next: { q?: string; cuisine?: string; course?: string; diet?: string[]; all?: boolean }) => {
    const p = new URLSearchParams()
    const nq = next.q ?? q
    const nc = next.cuisine ?? cuisine
    const nco = next.course ?? course
    const nd = next.diet ?? diets
    const na = next.all ?? showAll
    if (nq) p.set('q', nq)
    if (nc) p.set('cuisine', nc)
    if (nco) p.set('course', nco)
    nd.forEach((d) => p.append('diet', d))
    if (na) p.set('all', '1')
    setParams(p, { replace: true })
  }
  const filtered = !!(q || cuisine || course || diets.length)
  const fitLabel = profile
    ? [...profile.diets.map(pretty), ...profile.allergies.map((a) => `no ${a.replace('-', ' ')}`)].join(', ')
    : ''

  return (
    <div>
      <p className="eyebrow">Explore</p>
      <h1 className="mt-2 text-4xl font-semibold sm:text-5xl">Find your next favourite</h1>

      <form onSubmit={(e) => { e.preventDefault(); update({ q: text.trim() }) }}
        className="mt-6 flex items-center gap-2 rounded-full border border-cream-200 bg-cream-50 p-2 pl-5 shadow-soft focus-within:border-honey-300">
        <Search className="h-5 w-5 text-ink-400" />
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Try “curry”, “chickpeas” or “tacos”"
          aria-label="Search recipes" data-testid="explore-search"
          className="min-w-0 flex-1 bg-transparent py-2 outline-none placeholder:text-ink-400" />
        {text && (
          <button type="button" aria-label="Clear search" onClick={() => { setText(''); update({ q: '' }) }}
            className="rounded-full p-2 text-ink-400 hover:bg-cream-200"><X className="h-4 w-4" /></button>
        )}
        <button type="submit" className="rounded-lg bg-forest-600 px-5 py-2 text-sm font-semibold text-cream-50">Search</button>
      </form>

      {meta && (
        <div className="mt-6 space-y-3">
          <div className="-mx-5 flex gap-2 overflow-x-auto px-5 pb-1 [scrollbar-width:none]" data-testid="cuisine-filter">
            <Chip on={!cuisine} onClick={() => update({ cuisine: '' })}>All cuisines</Chip>
            {meta.cuisines.map((c) => (
              <Chip key={c} on={cuisine === c} onClick={() => update({ cuisine: cuisine === c ? '' : c })}>
                {pretty(c)}
              </Chip>
            ))}
          </div>
          {meta.courses.length > 0 && (
            <div className="-mx-5 flex gap-2 overflow-x-auto px-5 pb-1 [scrollbar-width:none]" data-testid="course-filter">
              {meta.courses.map((c) => {
                const on = course === c
                return (
                  <button key={c} onClick={() => update({ course: on ? '' : c })} aria-pressed={on}
                    className={`whitespace-nowrap rounded-full px-3 py-1.5 text-xs font-semibold transition ${on ? 'bg-forest-600 text-cream-50' : 'bg-cream-200 text-ink-700 hover:bg-cream-300'}`}>
                    {courseLabel(c)}
                  </button>
                )
              })}
            </div>
          )}
          <div className="flex flex-wrap items-center gap-2">
            {restrictive && (
              <button onClick={() => update({ all: fitsMe })} aria-pressed={fitsMe} data-testid="fits-me"
                title={fitsMe ? 'Showing only recipes that fit your diet' : 'Showing every recipe'}
                className={`mr-2 inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold ring-1 transition ${fitsMe ? 'bg-sage-600 text-cream-50 ring-sage-600' : 'bg-cream-50 text-ink-700 ring-cream-300 hover:ring-sage-300'}`}>
                <ShieldCheck className="h-3.5 w-3.5" /> Fits my diet{fitsMe && fitLabel ? ` · ${fitLabel}` : ''}
              </button>
            )}
            <span className="mr-1 text-sm font-medium text-ink-500">Diet</span>
            {meta.diets.map((d) => {
              const locked = fitsMe && profile!.diets.includes(d)
              const on = diets.includes(d) || locked
              return (
                <button key={d} disabled={locked}
                  onClick={() => update({ diet: diets.includes(d) ? diets.filter((x) => x !== d) : [...diets, d] })} aria-pressed={on}
                  className={`rounded-full px-3 py-1.5 text-xs font-semibold transition disabled:cursor-default ${on ? 'bg-sage-600 text-cream-50' : 'bg-sage-50 text-sage-700 hover:bg-sage-100'}`}>
                  {pretty(d)}
                </button>
              )
            })}
            {filtered && (
              <button onClick={() => { setText(''); setParams(showAll ? new URLSearchParams('all=1') : new URLSearchParams(), { replace: true }) }}
                className="ml-auto text-sm font-semibold text-honey-700 hover:underline">Clear filters</button>
            )}
          </div>
        </div>
      )}

      <div className="mt-8" data-testid="explore-results" aria-busy={loading}>
        {error && <ErrorBox error={error} />}
        {!data && !error && <TileSkeletons />}
        {data && (
          <>
            <p className="mb-4 text-sm text-ink-500">
              {data.total.toLocaleString()} recipe{data.total === 1 ? '' : 's'}
              {fitsMe && <span className="text-sage-700"> that fit your diet</span>}
            </p>
            {data.items.length === 0 ? (
              <Empty icon={<SearchX className="h-6 w-6" />} title="No recipes found">
                Try a different search or remove a filter{fitsMe ? ', or turn off “Fits my diet”' : ''}.
              </Empty>
            ) : (
              <>
                <div className={`grid gap-5 transition-opacity sm:grid-cols-2 lg:grid-cols-3 ${loading ? 'opacity-50' : ''}`}>
                  {data.items.map((r) => <RecipeTile key={r.recipe_id} recipe={r} profile={profile} />)}
                </div>
                {data.items.length < data.total && (
                  <div className="mt-8 flex justify-center">
                    <Button variant="secondary" onClick={loadMore} loading={more} data-testid="load-more">
                      Show more recipes
                    </Button>
                  </div>
                )}
              </>
            )}
          </>
        )}
      </div>
    </div>
  )
}

function TileSkeletons() {
  return (
    <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3" aria-hidden>
      {Array.from({ length: 6 }, (_, i) => (
        <div key={i} className="card animate-pulse p-3">
          <div className="aspect-[4/3] rounded-lg bg-cream-200" />
          <div className="mt-4 h-5 w-3/4 rounded bg-cream-200" />
          <div className="mt-2 h-4 w-1/2 rounded bg-cream-200" />
        </div>
      ))}
    </div>
  )
}
