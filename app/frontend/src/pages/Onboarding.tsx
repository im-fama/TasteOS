import { ArrowLeft, ArrowRight, Check } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api'
import PantryEditor from '../components/PantryEditor'
import ProfileForm from '../components/ProfileForm'
import { Button, Logo } from '../components/ui'
import { useSession } from '../session'

const STEPS = ['Your taste', 'Your kitchen']

/** Two-step, full-screen onboarding for new accounts. */
export default function Onboarding() {
  const { user, refreshUser, signOut } = useSession()
  const nav = useNavigate()
  const [step, setStep] = useState(0)
  const [pantry, setPantry] = useState<string[]>([])
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => { if (user) api.pantry(user.id).then((p) => setPantry(p.items)).catch(() => {}) }, [user])
  if (!user) return null

  const finish = async () => {
    setSaving(true)
    setError(null)
    try {
      await api.savePantry(user.id, pantry)
      nav('/home', { replace: true })
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="min-h-screen">
      <header className="mx-auto flex h-20 max-w-4xl items-center justify-between px-5">
        <Logo to="/onboarding" />
        <button onClick={() => signOut()} className="text-sm font-semibold text-ink-500 hover:text-ink-900">Sign out</button>
      </header>
      <main className="mx-auto max-w-4xl px-5 pb-20">
        <ol className="mb-10 flex items-center gap-3" aria-label="Progress">
          {STEPS.map((s, i) => (
            <li key={s} className="flex flex-1 items-center gap-3">
              <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-sm font-semibold transition ${
                i < step ? 'bg-sage-500 text-cream-50' : i === step ? 'bg-forest-600 text-honey-300' : 'bg-cream-200 text-ink-500'}`}>
                {i < step ? <Check className="h-4 w-4" /> : i + 1}
              </span>
              <span className={`text-sm font-semibold ${i === step ? 'text-ink-900' : 'text-ink-400'}`}>{s}</span>
              {i < STEPS.length - 1 && <span className={`h-px flex-1 ${i < step ? 'bg-sage-500' : 'bg-cream-300'}`} />}
            </li>
          ))}
        </ol>

        {step === 0 ? (
          <div className="animate-fade-up">
            <p className="eyebrow">Step 1 of 2</p>
            <h1 className="mt-2 text-4xl font-semibold sm:text-5xl">Hi {user.display_name}, how do you eat?</h1>
            <p className="mb-8 mt-3 text-lg text-ink-500">This shapes every recommendation. You can change it any time.</p>
            <ProfileForm
              initial={{ diets: [], allergies: [], cuisines: [], liked_ingredients: [], disliked_ingredients: [] }}
              submitLabel={<>Continue <ArrowRight className="h-4 w-4" /></>}
              onSubmit={async (p) => {
                await api.saveProfile(user.id, p)
                await refreshUser()
                setStep(1)
                window.scrollTo({ top: 0 })
              }}
            />
          </div>
        ) : (
          <div className="animate-fade-up">
            <p className="eyebrow">Step 2 of 2</p>
            <h1 className="mt-2 text-4xl font-semibold sm:text-5xl">What's in your kitchen?</h1>
            <p className="mb-8 mt-3 text-lg text-ink-500">We'll rank recipes by what you can make right now. A handful of staples is plenty.</p>
            <div className="card p-6">
              <PantryEditor items={pantry} onChange={setPantry} />
            </div>
            {error && <p className="mt-4 rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}
            <div className="mt-8 flex items-center gap-3">
              <Button variant="ghost" onClick={() => setStep(0)}><ArrowLeft className="h-4 w-4" /> Back</Button>
              <Button size="lg" onClick={finish} loading={saving} data-testid="save-pantry">
                Show my recipes <ArrowRight className="h-4 w-4" />
              </Button>
              <span className="text-sm text-ink-500">{pantry.length} ingredient{pantry.length === 1 ? '' : 's'}</span>
            </div>
          </div>
        )}
      </main>
    </div>
  )
}
