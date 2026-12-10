import { ArrowLeftRight, ArrowRight, ShieldAlert, ShieldCheck } from 'lucide-react'
import { useState } from 'react'
import { api } from '../api'
import { useSession } from '../session'
import type { ModifyResponse, Profile, Recipe } from '../types'
import { Button, ChipGroup, Tag } from './ui'

/** "Make it work for me": choose constraints, call /modify, show diff, guardrail and cost. */
export default function ModifyPanel({
  recipe, profile, missing, onResult,
}: { recipe: Recipe; profile: Profile | null; missing: string[]; onResult: (r: ModifyResponse | null) => void }) {
  const { user, meta } = useSession()
  const [diets, setDiets] = useState<string[]>(profile?.diets.filter((d) => !recipe.diet_tags.includes(d)) ?? [])
  const [allergies, setAllergies] = useState<string[]>(profile?.allergies.filter((a) => recipe.allergens.includes(a)) ?? [])
  const [swapMissing, setSwapMissing] = useState(false)
  const [notes, setNotes] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<ModifyResponse | null>(null)

  const run = async () => {
    if (!user) return
    setLoading(true)
    setError(null)
    try {
      const r = await api.modify(recipe.recipe_id, user.id, {
        diets, allergies, exclude_ingredients: [], missing_ingredients: swapMissing ? missing : [], notes: notes || null,
      })
      setResult(r)
      onResult(r)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setLoading(false)
    }
  }
  const nothingSelected = !diets.length && !allergies.length && !swapMissing && !notes.trim()

  return (
    <section className="card overflow-hidden" data-testid="modify-panel">
      <div className="bg-gradient-to-br from-honey-100 to-cream-50 p-6 pb-5">
        <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-forest-600 text-honey-300">
          <ArrowLeftRight className="h-5 w-5" />
        </span>
        <h2 className="mt-3 text-xl font-semibold">Make it work for me</h2>
        <p className="mt-1 text-sm text-ink-500">Adapt this recipe for a diet or an allergy, or swap what you don't have.</p>
      </div>

      {meta && (
        <div className="space-y-5 p-6 pt-5">
          <div>
            <p className="label">Make it</p>
            <ChipGroup options={meta.diets} value={diets} onChange={setDiets} testId="modify-diets" />
          </div>
          <div>
            <p className="label">Remove allergens</p>
            <ChipGroup options={meta.allergens} value={allergies} onChange={setAllergies} testId="modify-allergies" />
          </div>
          {missing.length > 0 && (
            <label className="flex cursor-pointer items-start gap-3 rounded-lg border border-cream-300 bg-cream-100 p-3 text-sm">
              <input type="checkbox" checked={swapMissing} onChange={(e) => setSwapMissing(e.target.checked)} className="mt-0.5 h-4 w-4 accent-honey-500" />
              <span>
                <span className="font-semibold">Swap what I don't have</span>
                <span className="mt-0.5 block text-xs text-ink-500">{missing.join(', ')}</span>
              </span>
            </label>
          )}
          <input value={notes} onChange={(e) => setNotes(e.target.value)} maxLength={500} className="input text-sm"
            placeholder="Anything else? e.g. make it less spicy" />
          <Button onClick={run} loading={loading} disabled={nothingSelected} className="w-full" data-testid="run-modify">
            {loading ? 'Rewriting…' : <>Rewrite recipe <ArrowRight className="h-4 w-4" /></>}
          </Button>
          {error && <p className="text-sm text-red-700">{error}</p>}
        </div>
      )}

      {result && <ModifyResult r={result} />}
    </section>
  )
}

function ModifyResult({ r }: { r: ModifyResponse }) {
  const changes = r.diff.filter((d) => d.action !== 'step_change')
  const stepNote = r.diff.find((d) => d.action === 'step_change')
  return (
    <div className="animate-fade-up space-y-4 border-t border-cream-200 bg-cream-100/60 p-6" data-testid="modify-result">
      {r.guardrail.passed ? (
        <div className="flex items-center gap-3 rounded-lg bg-sage-50 p-3 text-sage-700" data-testid="guardrail-pass">
          <ShieldCheck className="h-5 w-5" />
          <div><p className="text-sm font-semibold">Safety check passed</p><p className="text-xs">Re-checked for your diet and allergens</p></div>
        </div>
      ) : (
        <div className="flex items-start gap-3 rounded-lg bg-red-50 p-3 text-red-700" data-testid="guardrail-fail">
          <ShieldAlert className="mt-0.5 h-5 w-5" />
          <div><p className="text-sm font-semibold">Don't use this version</p><p className="text-xs">{r.guardrail.violations.join('; ')}</p></div>
        </div>
      )}

      <div>
        <h3 className="mb-2 font-sans text-sm font-semibold text-ink-700">What changed</h3>
        {changes.length === 0 ? (
          <p className="text-sm text-ink-500">Nothing needed changing. This recipe already fits.</p>
        ) : (
          <ul className="space-y-2" data-testid="diff">
            {changes.map((d, i) => (
              <li key={i} className="rounded-lg bg-cream-50 p-3 text-sm shadow-soft">
                <div className="flex flex-wrap items-center gap-2">
                  {d.original && <span className="rounded-lg bg-red-50 px-2 py-0.5 text-red-700 line-through decoration-red-300">{d.original}</span>}
                  {d.action === 'replace' && <ArrowRight className="h-3.5 w-3.5 text-ink-400" />}
                  {d.replacement && <span className="rounded-lg bg-sage-100 px-2 py-0.5 font-medium text-sage-700">{d.replacement}</span>}
                  {d.action === 'remove' && <span className="text-xs text-ink-500">removed</span>}
                </div>
                <p className="mt-1 text-xs text-ink-500">{d.reason}</p>
              </li>
            ))}
          </ul>
        )}
        {stepNote && <p className="mt-2 text-xs text-ink-500">{stepNote.reason}</p>}
      </div>

      {r.notice && <p className="text-xs text-ink-500">{r.notice}</p>}
      <div className="flex flex-wrap items-center gap-2 border-t border-cream-200 pt-3 text-xs text-ink-500" data-testid="usage">
        {r.fallback_used && <Tag tone="honey">Rules-only</Tag>}
        <span>{r.usage.model}</span>·<span>{r.usage.prompt_tokens + r.usage.completion_tokens} tokens</span>·
        <span>${r.usage.cost_usd.toFixed(4)}</span>·<span>{Math.round(r.usage.latency_ms)} ms</span>
      </div>
    </div>
  )
}
