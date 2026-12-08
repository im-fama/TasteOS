import { ArrowLeft, Check, ChefHat, CircleAlert, Clock, Users } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router-dom'
import { api, track } from '../api'
import ModifyPanel from '../components/ModifyPanel'
import { Button, difficulty, ErrorBox, HeartButton, pretty, RecipeImage, Spinner, Stars, Tag, Toast } from '../components/ui'
import { useSession } from '../session'
import type { ModifyResponse, Profile, Recipe } from '../types'

const STAPLES = ['salt', 'black pepper', 'water']

export default function RecipePage() {
  const { id } = useParams()
  const recipeId = Number(id)
  const { user } = useSession()
  const nav = useNavigate()
  const location = useLocation() as { state?: { requestId?: string } }
  const requestId = location.state?.requestId ?? null

  const [recipe, setRecipe] = useState<Recipe | null>(null)
  const [pantry, setPantry] = useState<string[]>([])
  const [profile, setProfile] = useState<Profile | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [mod, setMod] = useState<ModifyResponse | null>(null)
  const [view, setView] = useState<'original' | 'modified'>('original')
  const [rating, setRating] = useState(0)
  const [cooked, setCooked] = useState(false)
  const [done, setDone] = useState<Set<number>>(new Set())
  const [toast, setToast] = useState<string | null>(null)
  const clearToast = useCallback(() => setToast(null), [])

  useEffect(() => {
    if (!user) return
    setError(null)
    window.scrollTo({ top: 0 })
    Promise.all([api.recipe(recipeId), api.pantry(user.id), api.profile(user.id)]).then(
      ([r, p, pr]) => { setRecipe(r); setPantry(p.items); setProfile(pr) },
      (e) => setError(e.message),
    )
  }, [recipeId, user])

  if (!user) return null
  if (error) return <ErrorBox error={error} />
  if (!recipe) return <Spinner />

  const sendFeedback = async (event_type: 'rating' | 'cooked', extra: { rating?: number } = {}) => {
    try {
      await api.feedback({
        user_id: user.id, recipe_id: recipe.recipe_id, event_type, request_id: requestId, ...extra,
        context: mod ? { modify_request_id: mod.request_id, modifier_version: mod.modifier_version, view } : undefined,
      })
      return true
    } catch (e) {
      setToast(`Couldn't save: ${(e as Error).message}`)
      return false
    }
  }
  const rate = async (n: number) => {
    setRating(n)
    if (await sendFeedback('rating', { rating: n })) setToast('Thanks! Your rating improves future picks.')
  }
  const markCooked = async () => {
    if (await sendFeedback('cooked')) { setCooked(true); setToast('Nice! Marked as cooked.') }
  }
  const onModified = (r: ModifyResponse | null) => {
    setMod(r)
    if (!r) return
    setView('modified')
    track({
      user_id: user.id, recipe_id: recipe.recipe_id, event_type: 'modify', request_id: requestId,
      context: { modify_request_id: r.request_id, modifier_version: r.modifier_version, guardrail_passed: r.guardrail.passed },
    })
  }

  const showing = view === 'modified' && mod ? mod.modified : recipe
  const have = new Set(pantry)
  const missing = recipe.ingredients.filter((i) => !have.has(i) && !STAPLES.includes(i))
  const conflicts = profile
    ? [
        ...profile.diets.filter((d) => !showing.diet_tags.includes(d)).map((d) => `not ${pretty(d).toLowerCase()}`),
        ...profile.allergies.filter((a) => showing.allergens.includes(a)).map((a) => `contains ${a}`),
      ]
    : []

  return (
    <div className="animate-fade-up">
      <button onClick={() => (window.history.length > 1 ? nav(-1) : nav('/home'))}
        className="inline-flex items-center gap-1.5 rounded-full px-3 py-2 text-sm font-semibold text-ink-500 hover:bg-cream-200 hover:text-ink-900">
        <ArrowLeft className="h-4 w-4" /> Back
      </button>

      {/* hero */}
      <section className="mt-4 grid gap-8 lg:grid-cols-[1.15fr_1fr] lg:items-center">
        <div className="relative">
          <RecipeImage recipe={recipe} size="full" className="aspect-[4/3] w-full shadow-lift" rounded="rounded-[2rem]" />
          <HeartButton recipeId={recipe.recipe_id} className="absolute right-4 top-4 h-12 w-12" />
          {recipe.image_representative && (
            <span data-testid="photo-note" title="Our recipe data has no photos, so this shows a similar dish."
              className="absolute bottom-4 left-4 rounded-full bg-ink-900/55 px-3 py-1 text-xs font-medium text-white backdrop-blur-sm">
              Representative photo
            </span>
          )}
        </div>
        <div>
          {recipe.cuisine && <p className="eyebrow">{pretty(recipe.cuisine)}</p>}
          <h1 className="mt-2 text-4xl font-semibold leading-tight sm:text-5xl" data-testid="recipe-title">{showing.name}</h1>
          <p className="mt-4 text-lg leading-relaxed text-ink-500">{recipe.description}</p>
          <div className="mt-6 grid grid-cols-3 gap-3">
            <Stat icon={<Clock className="h-5 w-5" />} label="Time" value={recipe.minutes ? `${recipe.minutes} min` : '-'} />
            <Stat icon={<ChefHat className="h-5 w-5" />} label="Level" value={difficulty(recipe)} />
            <Stat icon={<Users className="h-5 w-5" />} label="Rating" value={recipe.avg_rating ? `${recipe.avg_rating.toFixed(1)} ★` : 'New'} />
          </div>
          <div className="mt-5 flex flex-wrap gap-1.5">
            {showing.diet_tags.map((t) => <Tag key={t} tone="sage"><Check className="h-3 w-3" />{pretty(t)}</Tag>)}
            {showing.allergens.map((a) => <Tag key={a} tone="honey">Contains {a}</Tag>)}
          </div>
          {conflicts.length > 0 && (
            <p className="mt-4 flex items-start gap-2 rounded-2xl bg-honey-50 p-3 text-sm text-honey-700">
              <CircleAlert className="mt-0.5 h-4 w-4 shrink-0" />
              This version is {conflicts.join(' and ')}. Use “Make it work for me” to adapt it.
            </p>
          )}
        </div>
      </section>

      {/* version switch */}
      {mod && (
        <div className="mt-10 inline-flex rounded-full border border-cream-200 bg-cream-50 p-1 shadow-soft" role="tablist">
          {(['original', 'modified'] as const).map((v) => (
            <button key={v} role="tab" aria-selected={view === v} onClick={() => setView(v)} data-testid={`view-${v}`}
              className={`rounded-full px-5 py-2 text-sm font-semibold transition ${view === v ? 'bg-ink-900 text-cream-50' : 'text-ink-500 hover:text-ink-900'}`}>
              {v === 'original' ? 'Original' : 'Your version'}
            </button>
          ))}
        </div>
      )}

      <div className="mt-8 grid gap-8 lg:grid-cols-[1fr_380px]">
        <div className="grid gap-8 md:grid-cols-[minmax(0,280px)_1fr]">
          <section className="card h-fit p-6">
            <div className="flex items-baseline justify-between">
              <h2 className="text-2xl font-semibold">Ingredients</h2>
              <span className="text-xs text-ink-500">{showing.ingredients.filter((i) => have.has(i)).length} in pantry</span>
            </div>
            <ul className="mt-4 space-y-2.5 text-sm" data-testid="ingredients">
              {showing.ingredients_raw.map((line, i) => {
                const name = showing.ingredients[i]
                const got = name ? have.has(name) || STAPLES.includes(name) : false
                return (
                  <li key={i} className="flex items-start gap-3">
                    <span className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full ${got ? 'bg-sage-500 text-cream-50' : 'border border-cream-300'}`}
                      title={got ? 'In your pantry' : 'Not in your pantry'}>
                      {got && <Check className="h-3 w-3" strokeWidth={3} />}
                    </span>
                    <span className={got ? '' : 'text-ink-700'}>{line}</span>
                  </li>
                )
              })}
            </ul>
          </section>

          <section>
            <h2 className="text-2xl font-semibold">Method</h2>
            <ol className="mt-4 space-y-3">
              {showing.steps.map((s, i) => (
                <li key={i}>
                  <button onClick={() => setDone((d) => { const n = new Set(d); if (n.has(i)) n.delete(i); else n.add(i); return n })}
                    className={`flex w-full gap-4 rounded-2xl p-4 text-left transition ${done.has(i) ? 'bg-cream-200/60 text-ink-400' : 'bg-cream-50 hover:bg-cream-50/60 shadow-soft'}`}>
                    <span className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full font-display text-sm font-semibold ${done.has(i) ? 'bg-sage-500 text-cream-50' : 'bg-honey-100 text-honey-700'}`}>
                      {done.has(i) ? <Check className="h-4 w-4" /> : i + 1}
                    </span>
                    <span className={`pt-1 leading-relaxed ${done.has(i) ? 'line-through' : ''}`}>{s}</span>
                  </button>
                </li>
              ))}
            </ol>
            <p className="mt-3 text-xs text-ink-400">Tip: tap a step to tick it off while you cook.</p>
          </section>
        </div>

        <aside className="space-y-5 lg:sticky lg:top-24 lg:h-fit">
          <section className="card p-6" data-testid="rating-widget">
            <h2 className="text-xl font-semibold">How was it?</h2>
            <p className="mb-4 mt-1 text-sm text-ink-500">Your rating trains the next version of the model.</p>
            <Stars value={rating} onRate={rate} />
            <Button variant={cooked ? 'secondary' : 'dark'} className="mt-5 w-full" onClick={markCooked} disabled={cooked} data-testid="cooked">
              {cooked ? <><Check className="h-4 w-4" /> Cooked it</> : 'I cooked this'}
            </Button>
          </section>
          <ModifyPanel recipe={recipe} profile={profile} missing={missing} onResult={onModified} />
        </aside>
      </div>
      <Toast message={toast} onDone={clearToast} />
    </div>
  )
}

function Stat({ icon, label, value }: { icon: React.ReactNode; label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-cream-200 bg-cream-50 p-3 text-center shadow-soft">
      <span className="mx-auto flex h-9 w-9 items-center justify-center rounded-full bg-honey-100 text-honey-700">{icon}</span>
      <p className="mt-2 text-xs text-ink-500">{label}</p>
      <p className="font-semibold">{value}</p>
    </div>
  )
}
