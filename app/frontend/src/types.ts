// Mirrors contracts/openapi.json (backend: app/backend/tasteos_api/schemas.py)

export interface User {
  id: number
  username: string
  display_name: string
  email: string | null
  is_demo: boolean
  persona_blurb: string | null
  onboarded: boolean
  created_at: string
}

export interface ProfileIn {
  diets: string[]
  allergies: string[]
  cuisines: string[]
  liked_ingredients: string[]
  disliked_ingredients: string[]
}

export interface Profile extends ProfileIn {
  user_id: number
  onboarded: boolean
  updated_at: string | null
}

export interface Meta {
  diets: string[]
  allergens: string[]
  cuisines: string[]
  courses: string[]
  event_types: string[]
}

export interface RecipeSummary {
  recipe_id: number
  name: string
  description: string
  minutes: number | null
  cuisine: string | null
  course?: string | null
  ingredients: string[]
  diet_tags: string[]
  allergens: string[]
  avg_rating: number | null
  n_ratings: number
  image_url: string | null
  /** true when image_url shows this kind of dish, not this exact recipe */
  image_representative?: boolean
}

export interface Recipe extends RecipeSummary {
  ingredients_raw: string[]
  steps: string[]
}

export interface PantryMatch {
  matched: string[]
  missing: string[]
  ratio: number
}

export interface RecommendationItem {
  recipe: RecipeSummary
  score: number
  reasons: string[]
  pantry_match: PantryMatch
}

export interface RecommendResponse {
  request_id: string
  model_version: string
  user_id: number
  items: RecommendationItem[]
}

export interface ModifyConstraints {
  diets: string[]
  allergies: string[]
  exclude_ingredients: string[]
  missing_ingredients: string[]
  notes?: string | null
}

export interface DiffEntry {
  action: 'replace' | 'remove' | 'add' | 'step_change'
  original: string | null
  replacement: string | null
  reason: string
}

export interface ModifyResponse {
  request_id: string
  recipe_id: number
  modifier_version: string
  original: Recipe
  modified: {
    name: string
    ingredients: string[]
    ingredients_raw: string[]
    steps: string[]
    diet_tags: string[]
    allergens: string[]
  }
  diff: DiffEntry[]
  guardrail: { passed: boolean; violations: string[]; checked_by: string }
  usage: { model: string; prompt_tokens: number; completion_tokens: number; cost_usd: number; latency_ms: number }
  fallback_used: boolean
  notice: string | null
}

export type EventType = 'rating' | 'cooked' | 'skip' | 'click' | 'modify' | 'save' | 'unsave'

export interface FeedbackIn {
  user_id: number
  recipe_id: number
  event_type: EventType
  rating?: number
  review?: string
  request_id?: string | null
  model_version?: string | null
  context?: Record<string, unknown>
}

export interface FeedbackOut extends FeedbackIn {
  id: number
  created_at: string
}

export interface AuthResponse {
  token: string
  expires_in: number
  user: User
}

export interface RecipePage {
  total: number
  items: RecipeSummary[]
}
