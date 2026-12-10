import { CakeSlice, ChartNoAxesColumnIncreasing, CircleAlert, Clock, CookingPot, Croissant, CupSoda, EggFried, Heart, LoaderCircle, Salad, Sandwich, Soup, Star, UtensilsCrossed, X, type LucideIcon } from 'lucide-react'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useSession } from '../session'
import type { RecipeSummary } from '../types'

// ---------------------------------------------------------------- helpers

export const pretty = (s: string) => s.replace(/-/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())

export function difficulty(r: Pick<RecipeSummary, 'minutes' | 'ingredients'>): 'Easy' | 'Medium' | 'Hard' {
  const m = r.minutes ?? 30
  const n = r.ingredients.length
  if (m <= 25 && n <= 8) return 'Easy'
  if (m > 60 || n > 10) return 'Hard'
  return 'Medium'
}

export function greeting(d = new Date()) {
  const h = d.getHours()
  return h < 12 ? 'Good morning' : h < 18 ? 'Good afternoon' : 'Good evening'
}

const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(' ')

// ---------------------------------------------------------------- brand

export function Logo({ className = '', to = '/' }: { className?: string; to?: string }) {
  return (
    <Link to={to} aria-label="TasteOS home"
      className={cx('inline-flex items-center gap-2 font-display text-xl font-bold tracking-tight text-ink-900', className)}>
      <span className="flex h-7 w-7 items-center justify-center rounded-md bg-forest-600 text-sm font-extrabold text-cream-50" aria-hidden>T</span>
      TasteOS
    </Link>
  )
}

// ---------------------------------------------------------------- imagery

/** Cover palettes for recipes without a photo (data-v1 has none). Deterministic per recipe. */
const COVER_TONES = [
  'bg-honey-100 text-honey-700',
  'bg-sage-100 text-sage-700',
  'bg-cream-200 text-ink-700',
  'bg-forest-600 text-honey-300',
  'bg-sage-600 text-cream-50',
  'bg-honey-300 text-ink-900',
]

const COURSES: Record<string, { label: string; icon: LucideIcon }> = {
  'main-dish': { label: 'Main', icon: UtensilsCrossed },
  desserts: { label: 'Dessert', icon: CakeSlice },
  'side-dishes': { label: 'Side', icon: Salad },
  appetizers: { label: 'Starter', icon: Sandwich },
  breakfast: { label: 'Breakfast', icon: EggFried },
  breads: { label: 'Bakery', icon: Croissant },
  lunch: { label: 'Lunch', icon: Sandwich },
  'soups-stews': { label: 'Soup & stew', icon: Soup },
  beverages: { label: 'Drink', icon: CupSoda },
  salads: { label: 'Salad', icon: Salad },
}

export const courseLabel = (course?: string | null) => (course ? COURSES[course]?.label ?? pretty(course) : null)

/** Pick a line icon that matches the kind of dish. */
function dishIcon(name: string, course?: string | null): LucideIcon {
  if (course && COURSES[course]) return COURSES[course].icon
  const n = name.toLowerCase()
  if (/soup|stew|curry|korma|dal|chili|bolognese|masala/.test(n)) return Soup
  if (/salad|bowl|quinoa/.test(n)) return Salad
  if (/cookie|cake|pudding|pie|brownie|dessert|muffin/.test(n)) return CakeSlice
  if (/smoothie|shake|drink|punch|lemonade|tea|coffee|cocktail/.test(n)) return CupSoda
  if (/bread|roll|bun|scone|croissant|biscuit/.test(n)) return Croissant
  if (/egg|omelet|pancake|waffle|breakfast/.test(n)) return EggFried
  if (/taco|toast|wrap|pita|burger|sandwich/.test(n)) return Sandwich
  return CookingPot
}

type CoverRecipe = Pick<RecipeSummary, 'recipe_id' | 'name' | 'image_url'> & {
  cuisine?: string | null
  course?: string | null
}

/** A designed cookbook-style cover, used when the catalogue has no photo. */
function RecipeCover({ recipe, size, className, rounded }: {
  recipe: CoverRecipe; size: 'small' | 'medium' | 'full'; className: string; rounded: string
}) {
  const tone = COVER_TONES[recipe.recipe_id % COVER_TONES.length]
  const Icon = dishIcon(recipe.name, recipe.course)
  const course = courseLabel(recipe.course)
  const cuisine = recipe.cuisine ? pretty(recipe.cuisine) : null
  const kicker = [cuisine, course].filter(Boolean).join(' · ')
  return (
    <div aria-hidden className={cx('relative isolate overflow-hidden', tone, rounded, className)}>
      {/* fine dot texture + soft light, so flat colour reads as a deliberate cover */}
      <span className="absolute inset-0 -z-10 opacity-[0.12] [background-image:radial-gradient(currentColor_1px,transparent_1.2px)] [background-size:14px_14px]" />
      <span className="absolute -right-1/4 -top-1/3 -z-10 h-[90%] w-[70%] rounded-full bg-white/10 blur-2xl" />
      {size === 'small' ? (
        <span className="flex h-full w-full items-center justify-center">
          <Icon className="h-6 w-6" strokeWidth={1.5} />
        </span>
      ) : size === 'medium' ? (
        <span className="flex h-full w-full flex-col justify-between p-4">
          <Icon className="h-7 w-7 opacity-90" strokeWidth={1.4} />
          {kicker && <span className="text-[0.65rem] font-semibold uppercase tracking-[0.18em] opacity-75">{kicker}</span>}
        </span>
      ) : (
        <span className="relative flex h-full w-full flex-col justify-between p-6 sm:p-8">
          <Icon className="pointer-events-none absolute -bottom-[12%] -right-[6%] h-[75%] w-auto opacity-[0.12]" strokeWidth={0.9} />
          <span className="flex items-start justify-between">
            {kicker ? <span className="text-xs font-semibold uppercase tracking-[0.2em] opacity-80">{kicker}</span> : <span />}
          </span>
          <span className="flex h-16 w-16 items-center justify-center rounded-lg bg-white/15 ring-1 ring-current/15 backdrop-blur-sm">
            <Icon className="h-8 w-8" strokeWidth={1.4} />
          </span>
        </span>
      )}
    </div>
  )
}

/** Recipe photo with a designed cover when the catalogue has no image. */
export function RecipeImage({
  recipe, size = 'medium', className = '', rounded = 'rounded-lg',
}: {
  recipe: CoverRecipe
  size?: 'small' | 'medium' | 'full'
  className?: string
  rounded?: string
}) {
  const [failed, setFailed] = useState(false)
  const src = recipe.image_url
    ? recipe.image_url.includes('themealdb.com') && size !== 'full'
      ? `${recipe.image_url}/${size}`
      : recipe.image_url
    : null
  if (!src || failed) return <RecipeCover recipe={recipe} size={size} className={className} rounded={rounded} />
  return (
    <img src={src} alt={recipe.name} loading="lazy" onError={() => setFailed(true)}
      className={cx('object-cover', rounded, className)} />
  )
}

export function RecipeMeta({ recipe, className = '' }: { recipe: RecipeSummary; className?: string }) {
  return (
    <p className={cx('flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-ink-500', className)}>
      {recipe.minutes != null && (
        <span className="inline-flex items-center gap-1"><Clock className="h-4 w-4" />{recipe.minutes} min</span>
      )}
      <span className="text-cream-400">•</span>
      <span className="inline-flex items-center gap-1">
        <ChartNoAxesColumnIncreasing className="h-4 w-4" />{difficulty(recipe)}
      </span>
      {recipe.avg_rating != null && (
        <>
          <span className="text-cream-400">•</span>
          <span className="inline-flex items-center gap-1">
            <Star className="h-4 w-4 fill-amber-400 text-amber-400" />{recipe.avg_rating.toFixed(1)}
          </span>
        </>
      )}
    </p>
  )
}

export function HeartButton({ recipeId, className = '' }: { recipeId: number; className?: string }) {
  const { saved, toggleSaved } = useSession()
  const on = saved.has(recipeId)
  return (
    <button type="button" aria-label={on ? 'Remove from saved' : 'Save recipe'} aria-pressed={on} data-testid="heart"
      onClick={(e) => { e.preventDefault(); e.stopPropagation(); toggleSaved(recipeId) }}
      className={cx(
        'flex h-11 w-11 shrink-0 items-center justify-center rounded-full border transition active:scale-95',
        on ? 'border-honey-300 bg-honey-300 text-ink-900' : 'border-cream-200 bg-cream-50 text-ink-700 shadow-soft hover:text-honey-600',
        className,
      )}>
      <Heart className={cx('h-5 w-5', on && 'fill-current')} />
    </button>
  )
}

// ---------------------------------------------------------------- controls

type BtnVariant = 'primary' | 'dark' | 'secondary' | 'ghost'
export function Button({
  children, variant = 'primary', size = 'md', className = '', loading = false, ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: BtnVariant; size?: 'sm' | 'md' | 'lg'; loading?: boolean }) {
  const styles: Record<BtnVariant, string> = {
    primary: 'bg-forest-600 text-cream-50 hover:bg-forest-700',
    dark: 'bg-forest-600 text-cream-50 hover:bg-forest-700',
    secondary: 'border border-cream-300 bg-cream-50 text-ink-900 hover:bg-cream-200',
    ghost: 'text-ink-700 hover:bg-cream-200',
  }
  const sizes = { sm: 'px-3.5 py-2 text-sm', md: 'px-5 py-2.5 text-sm', lg: 'px-7 py-3.5 text-base' }
  return (
    <button
      className={cx(
        'inline-flex items-center justify-center gap-2 rounded-lg font-semibold transition active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50',
        styles[variant], sizes[size], className,
      )}
      disabled={loading || props.disabled}
      {...props}
    >
      {loading && <LoaderCircle className="h-4 w-4 animate-spin" />}
      {children}
    </button>
  )
}

export function Chip({ on, children, onClick, className = '' }: { on: boolean; children: ReactNode; onClick?: () => void; className?: string }) {
  return (
    <button type="button" aria-pressed={on} onClick={onClick}
      className={cx(
        'whitespace-nowrap rounded-full border px-4 py-2 text-sm font-medium transition active:scale-[0.97]',
        on ? 'border-honey-300 bg-honey-300 text-ink-900 shadow-soft' : 'border-cream-300 bg-cream-50 text-ink-700 hover:border-honey-300',
        className,
      )}>
      {children}
    </button>
  )
}

export function ChipGroup({
  options, value, onChange, testId,
}: { options: string[]; value: string[]; onChange: (v: string[]) => void; testId?: string }) {
  return (
    <div className="flex flex-wrap gap-2" data-testid={testId}>
      {options.map((o) => {
        const on = value.includes(o)
        return (
          <Chip key={o} on={on} onClick={() => onChange(on ? value.filter((v) => v !== o) : [...value, o])}>
            {pretty(o)}
          </Chip>
        )
      })}
    </div>
  )
}

export function Tag({ children, tone = 'cream' }: { children: ReactNode; tone?: 'cream' | 'sage' | 'honey' | 'red' }) {
  const tones = {
    cream: 'bg-cream-200 text-ink-700',
    sage: 'bg-sage-100 text-sage-700',
    honey: 'bg-honey-100 text-honey-700',
    red: 'bg-red-50 text-red-700',
  }
  return <span className={cx('inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold', tones[tone])}>{children}</span>
}

/** Free-text tag input with ingredient autocomplete from the catalogue. */
export function TagInput({
  value, onChange, placeholder = 'Add an ingredient…', testId,
}: { value: string[]; onChange: (v: string[]) => void; placeholder?: string; testId?: string }) {
  const [text, setText] = useState('')
  const [suggestions, setSuggestions] = useState<string[]>([])
  const [open, setOpen] = useState(false)
  const timer = useRef<number | undefined>(undefined)

  useEffect(() => {
    window.clearTimeout(timer.current)
    if (!text.trim()) { setSuggestions([]); return }
    timer.current = window.setTimeout(() => {
      api.ingredients(text).then((r) => setSuggestions(r.items.filter((i) => !value.includes(i)))).catch(() => {})
    }, 150)
  }, [text, value])

  const add = (raw: string) => {
    const v = raw.trim().toLowerCase()
    if (v && !value.includes(v)) onChange([...value, v])
    setText('')
    setOpen(false)
  }

  return (
    <div className="relative" data-testid={testId}>
      <div className="flex flex-wrap gap-2 rounded-lg border border-cream-300 bg-cream-50 p-2.5 shadow-inset transition focus-within:border-honey-400 focus-within:ring-4 focus-within:ring-honey-100">
        {value.map((v) => (
          <span key={v} className="flex items-center gap-1 rounded-full bg-sage-100 py-1 pl-3 pr-1.5 text-sm font-medium text-sage-700">
            {v}
            <button type="button" aria-label={`remove ${v}`} onClick={() => onChange(value.filter((x) => x !== v))}
              className="rounded-full p-0.5 hover:bg-sage-200"><X className="h-3.5 w-3.5" /></button>
          </span>
        ))}
        <input
          value={text}
          onChange={(e) => { setText(e.target.value); setOpen(true) }}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ',') { e.preventDefault(); add(text) }
            if (e.key === 'Backspace' && !text && value.length) onChange(value.slice(0, -1))
          }}
          onBlur={() => setTimeout(() => setOpen(false), 150)}
          placeholder={placeholder}
          className="min-w-[10rem] flex-1 bg-transparent px-2 py-1 text-sm outline-none placeholder:text-ink-400"
        />
      </div>
      {open && suggestions.length > 0 && (
        <ul className="absolute z-30 mt-2 max-h-64 w-full overflow-auto rounded-lg border border-cream-200 bg-cream-50 p-1.5 shadow-lift">
          {suggestions.map((s) => (
            <li key={s}>
              <button type="button" onMouseDown={(e) => e.preventDefault()} onClick={() => add(s)}
                className="w-full rounded-xl px-3 py-2 text-left text-sm hover:bg-honey-50">{s}</button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export function Stars({ value, onRate }: { value: number; onRate?: (n: number) => void }) {
  const [hover, setHover] = useState(0)
  return (
    <div className="flex gap-1" onMouseLeave={() => setHover(0)} data-testid="stars">
      {[1, 2, 3, 4, 5].map((n) => (
        <button key={n} type="button" disabled={!onRate} aria-label={`${n} star${n > 1 ? 's' : ''}`}
          onMouseEnter={() => onRate && setHover(n)} onClick={() => onRate?.(n)}
          className="transition active:scale-90">
          <Star className={cx('h-8 w-8', (hover || value) >= n ? 'fill-amber-400 text-amber-400' : 'text-cream-300')} strokeWidth={1.5} />
        </button>
      ))}
    </div>
  )
}

// ---------------------------------------------------------------- states

export function Spinner({ label = 'Loading…' }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-3 py-16 text-ink-500" role="status">
      <LoaderCircle className="h-5 w-5 animate-spin text-honey-500" />
      {label}
    </div>
  )
}

export function ErrorBox({ error, onRetry }: { error: string; onRetry?: () => void }) {
  return (
    <div className="flex gap-3 rounded-lg border border-red-200 bg-red-50 p-4 text-red-800" role="alert">
      <CircleAlert className="mt-0.5 h-5 w-5 shrink-0" />
      <div>
        <p className="font-semibold">Something went wrong</p>
        <p className="mt-0.5 text-sm">{error}</p>
        {onRetry && <button onClick={onRetry} className="mt-2 text-sm font-semibold underline">Try again</button>}
      </div>
    </div>
  )
}

export function Empty({ icon, title, children }: { icon?: ReactNode; title: string; children?: ReactNode }) {
  return (
    <div className="card flex flex-col items-center px-6 py-14 text-center">
      {icon && <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-full bg-honey-100 text-honey-600">{icon}</div>}
      <p className="font-display text-xl font-semibold">{title}</p>
      {children && <div className="mt-2 max-w-sm text-ink-500">{children}</div>}
    </div>
  )
}

export function Toast({ message, onDone }: { message: string | null; onDone: () => void }) {
  useEffect(() => {
    if (!message) return
    const t = setTimeout(onDone, 2800)
    return () => clearTimeout(t)
  }, [message, onDone])
  if (!message) return null
  return (
    <div role="status" className="animate-fade-up fixed bottom-28 left-1/2 z-50 -translate-x-1/2 rounded-lg bg-forest-600 px-5 py-3 text-sm font-medium text-cream-50 shadow-lift md:bottom-8">
      {message}
    </div>
  )
}
