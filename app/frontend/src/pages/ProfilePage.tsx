import { ArrowLeftRight, Bookmark, BookmarkX, ChefHat, Eye, LogOut, Star, ThumbsDown } from 'lucide-react'
import { useCallback, useEffect, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import ProfileForm from '../components/ProfileForm'
import { Button, ErrorBox, Spinner, Toast } from '../components/ui'
import { useSession } from '../session'
import type { FeedbackOut, Profile } from '../types'

const EVENT: Record<string, { label: string; icon: ReactNode }> = {
  rating: { label: 'Rated', icon: <Star className="h-4 w-4" /> },
  cooked: { label: 'Cooked', icon: <ChefHat className="h-4 w-4" /> },
  skip: { label: 'Skipped', icon: <ThumbsDown className="h-4 w-4" /> },
  click: { label: 'Viewed', icon: <Eye className="h-4 w-4" /> },
  modify: { label: 'Adapted', icon: <ArrowLeftRight className="h-4 w-4" /> },
  save: { label: 'Saved', icon: <Bookmark className="h-4 w-4" /> },
  unsave: { label: 'Unsaved', icon: <BookmarkX className="h-4 w-4" /> },
}

export default function ProfilePage() {
  const { user, signOut } = useSession()
  const [profile, setProfile] = useState<Profile | null>(null)
  const [history, setHistory] = useState<FeedbackOut[]>([])
  const [error, setError] = useState<string | null>(null)
  const [toast, setToast] = useState<string | null>(null)
  const clearToast = useCallback(() => setToast(null), [])

  useEffect(() => {
    if (!user) return
    Promise.all([api.profile(user.id), api.history(user.id)]).then(
      ([p, h]) => { setProfile(p); setHistory(h) },
      (e) => setError(e.message),
    )
  }, [user])

  if (!user) return null
  if (error) return <ErrorBox error={error} />
  if (!profile) return <Spinner />

  const ratings = history.filter((h) => h.event_type === 'rating').length
  const cooked = history.filter((h) => h.event_type === 'cooked').length

  return (
    <div>
      <section className="card flex flex-col gap-6 p-6 sm:flex-row sm:items-center">
        <span className="flex h-20 w-20 shrink-0 items-center justify-center rounded-full bg-forest-600 font-display text-4xl text-honey-300">
          {user.display_name[0]?.toUpperCase()}
        </span>
        <div className="flex-1">
          <h1 className="text-3xl font-semibold">{user.display_name}</h1>
          <p className="text-ink-500">{user.email ?? 'Demo account'} · @{user.username}</p>
          <div className="mt-3 flex gap-6 text-sm">
            <span><b className="font-display text-lg">{ratings}</b> <span className="text-ink-500">ratings</span></span>
            <span><b className="font-display text-lg">{cooked}</b> <span className="text-ink-500">cooked</span></span>
          </div>
        </div>
        <Button variant="secondary" onClick={() => signOut()}><LogOut className="h-4 w-4" /> Sign out</Button>
      </section>

      <div className="mt-10 grid gap-10 lg:grid-cols-[1fr_340px]">
        <div>
          <h2 className="mb-5 text-3xl font-semibold">Taste profile</h2>
          <ProfileForm
            key={profile.updated_at ?? 'p'}
            initial={profile}
            submitLabel="Save changes"
            onSubmit={async (p) => {
              setProfile(await api.saveProfile(user.id, p))
              setToast('Profile saved. Your picks will update.')
            }}
          />
        </div>
        <aside>
          <h2 className="mb-5 text-3xl font-semibold">Recent activity</h2>
          {history.length === 0 ? (
            <p className="card p-6 text-sm text-ink-500">No activity yet. Rate a recipe to start training your feed.</p>
          ) : (
            <ul className="card divide-y divide-cream-200 overflow-hidden" data-testid="history">
              {history.map((h) => (
                <li key={h.id}>
                  <Link to={`/recipes/${h.recipe_id}`} className="flex items-center gap-3 px-4 py-3 text-sm hover:bg-cream-100">
                    <span className="flex h-8 w-8 items-center justify-center rounded-full bg-honey-100 text-honey-700">
                      {EVENT[h.event_type]?.icon}
                    </span>
                    <span className="flex-1">
                      {EVENT[h.event_type]?.label ?? h.event_type} recipe #{h.recipe_id}
                      {h.rating ? <span className="ml-1 text-honey-500">{'★'.repeat(h.rating)}</span> : null}
                    </span>
                    <span className="text-xs text-ink-400">{new Date(h.created_at).toLocaleDateString()}</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </aside>
      </div>
      <Toast message={toast} onDone={clearToast} />
    </div>
  )
}
