import { ArrowLeftRight, Check, ShoppingBasket, X } from 'lucide-react'
import { Link } from 'react-router-dom'
import type { Profile, RecipeSummary, RecommendationItem } from '../types'
import { HeartButton, pretty, RecipeImage, RecipeMeta, Tag } from './ui'

/** List row used in the personalised feed (thumbnail, meta, reasons, heart). */
export function RecipeRow({
  item, onOpen, onSkip,
}: { item: RecommendationItem; onOpen: () => void; onSkip: () => void }) {
  const { recipe, pantry_match: pm, reasons } = item
  const total = pm.matched.length + pm.missing.length
  return (
    <article data-testid="recipe-card"
      className="card group flex items-center gap-4 p-3 pr-4 transition hover:-translate-y-0.5 hover:shadow-lift sm:gap-5">
      <button onClick={onOpen} className="shrink-0" tabIndex={-1} aria-hidden>
        <RecipeImage recipe={recipe} size="medium" className="h-24 w-24 sm:h-28 sm:w-36" />
      </button>
      <div className="min-w-0 flex-1">
        <button onClick={onOpen} className="text-left">
          <h3 className="font-display text-lg font-semibold leading-snug group-hover:text-honey-700 sm:text-xl" data-testid="recipe-name">
            {recipe.name}
          </h3>
        </button>
        <RecipeMeta recipe={recipe} className="mt-1" />
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <Tag tone="sage"><ShoppingBasket className="h-3.5 w-3.5" /> {pm.matched.length}/{total} in your pantry</Tag>
          <span className="hidden text-xs text-ink-500 sm:inline" data-testid="reasons">
            {reasons.find((r) => !r.startsWith('Matches')) ?? reasons[0]}
          </span>
        </div>
      </div>
      <div className="flex flex-col items-center gap-2">
        <HeartButton recipeId={recipe.recipe_id} />
        <button onClick={onSkip} data-testid="skip" aria-label="Not for me" title="Not for me"
          className="flex h-8 w-8 items-center justify-center rounded-full text-ink-400 transition hover:bg-cream-200 hover:text-ink-700">
          <X className="h-4 w-4" />
        </button>
      </div>
    </article>
  )
}

/** Grid tile used on Explore and Saved. Shows how a recipe that doesn't fit the profile can be adapted. */
export function RecipeTile({ recipe, profile }: { recipe: RecipeSummary; profile?: Profile | null }) {
  const conflicts = profile
    ? [
        ...profile.diets.filter((d) => !recipe.diet_tags.includes(d)).map((d) => `Can be made ${pretty(d).toLowerCase()}`),
        ...profile.allergies.filter((a) => recipe.allergens.includes(a)).map((a) => `Can swap out ${a.replace('-', ' ')}`),
      ]
    : []
  return (
    <Link to={`/recipes/${recipe.recipe_id}`} data-testid="recipe-tile" data-cuisine={recipe.cuisine ?? ''}
      className="card group flex flex-col p-3 transition hover:-translate-y-1 hover:shadow-lift">
      <div className="relative">
        <RecipeImage recipe={recipe} size="medium" className="aspect-[4/3] w-full" />
        <HeartButton recipeId={recipe.recipe_id} className="absolute right-3 top-3" />
        {recipe.cuisine && recipe.image_url && (
          <span className="absolute bottom-3 left-3 rounded-full bg-cream-50/90 px-3 py-1 text-xs font-semibold backdrop-blur">
            {pretty(recipe.cuisine)}
          </span>
        )}
      </div>
      <div className="flex flex-1 flex-col px-2 pb-2 pt-4">
        <h3 className="font-display text-lg font-semibold leading-snug group-hover:text-honey-700">{recipe.name}</h3>
        <RecipeMeta recipe={recipe} className="mt-1.5" />
        <div className="mt-3 flex flex-wrap gap-1.5">
          {conflicts.length > 0 ? (
            <Tag tone="honey"><ArrowLeftRight className="h-3.5 w-3.5" /> {conflicts[0]}</Tag>
          ) : (
            recipe.diet_tags.slice(0, 3).map((t) => <Tag key={t} tone="sage"><Check className="h-3 w-3" />{pretty(t)}</Tag>)
          )}
        </div>
      </div>
    </Link>
  )
}
