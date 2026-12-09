import { Heart } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { RecipeTile } from '../components/RecipeCard'
import { Empty, ErrorBox, Spinner } from '../components/ui'
import { useSession } from '../session'
import type { RecipeSummary } from '../types'

export default function Saved() {
  const { user, saved } = useSession()
  const [recipes, setRecipes] = useState<RecipeSummary[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (user) api.saved(user.id).then(setRecipes, (e) => setError(e.message))
  }, [user])

  if (error) return <ErrorBox error={error} />
  if (!recipes) return <Spinner />
  // Hide immediately when un-hearted on this page.
  const visible = recipes.filter((r) => saved.has(r.recipe_id))

  return (
    <div>
      <p className="eyebrow">Your collection</p>
      <h1 className="mt-2 text-4xl font-semibold sm:text-5xl">Saved recipes</h1>
      <p className="mt-2 text-ink-500">{visible.length} recipe{visible.length === 1 ? '' : 's'} you want to cook.</p>
      <div className="mt-8">
        {visible.length === 0 ? (
          <Empty icon={<Heart className="h-6 w-6" />} title="Nothing saved yet">
            Tap the heart on any recipe to keep it here. <Link to="/home" className="font-semibold text-honey-700 underline">See your picks</Link>
          </Empty>
        ) : (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3" data-testid="saved-grid">
            {visible.map((r) => <RecipeTile key={r.recipe_id} recipe={r} />)}
          </div>
        )}
      </div>
    </div>
  )
}
