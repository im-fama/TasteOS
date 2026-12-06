import { Globe, Heart, ShieldAlert, ThumbsDown, Utensils } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { useSession } from '../session'
import type { ProfileIn } from '../types'
import { Button, ChipGroup, TagInput } from './ui'

export default function ProfileForm({
  initial, submitLabel, onSubmit,
}: { initial: ProfileIn; submitLabel: ReactNode; onSubmit: (p: ProfileIn) => Promise<void> }) {
  const { meta } = useSession()
  const [p, setP] = useState<ProfileIn>(initial)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const set = <K extends keyof ProfileIn>(k: K) => (v: ProfileIn[K]) => setP((old) => ({ ...old, [k]: v }))

  if (!meta) return <p className="text-ink-500">Loading options…</p>

  return (
    <form
      className="space-y-5"
      onSubmit={async (e) => {
        e.preventDefault()
        setSaving(true)
        setError(null)
        try { await onSubmit(p) } catch (err) { setError((err as Error).message) } finally { setSaving(false) }
      }}
    >
      <Section icon={<Utensils className="h-5 w-5" />} title="Dietary needs" hint="We'll never recommend something that breaks these.">
        <ChipGroup options={meta.diets} value={p.diets} onChange={set('diets')} testId="diets" />
      </Section>
      <Section icon={<ShieldAlert className="h-5 w-5" />} title="Allergies" hint="Recipes containing these are filtered out completely.">
        <ChipGroup options={meta.allergens} value={p.allergies} onChange={set('allergies')} testId="allergies" />
      </Section>
      <Section icon={<Globe className="h-5 w-5" />} title="Favourite cuisines" hint="We'll show more of these.">
        <ChipGroup options={meta.cuisines} value={p.cuisines} onChange={set('cuisines')} testId="cuisines" />
      </Section>
      <div className="grid gap-5 md:grid-cols-2">
        <Section icon={<Heart className="h-5 w-5" />} title="Ingredients you love">
          <TagInput value={p.liked_ingredients} onChange={set('liked_ingredients')} placeholder="e.g. garlic" />
        </Section>
        <Section icon={<ThumbsDown className="h-5 w-5" />} title="Ingredients you'd rather avoid">
          <TagInput value={p.disliked_ingredients} onChange={set('disliked_ingredients')} placeholder="e.g. mushrooms" />
        </Section>
      </div>
      {error && <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}
      <Button type="submit" size="lg" loading={saving} data-testid="save-profile">{submitLabel}</Button>
    </form>
  )
}

function Section({ icon, title, hint, children }: { icon: ReactNode; title: string; hint?: string; children: ReactNode }) {
  return (
    <section className="card p-6">
      <div className="mb-4 flex items-start gap-3">
        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-honey-100 text-honey-700">{icon}</span>
        <div>
          <h2 className="font-display text-xl font-semibold">{title}</h2>
          {hint && <p className="text-sm text-ink-500">{hint}</p>}
        </div>
      </div>
      {children}
    </section>
  )
}
