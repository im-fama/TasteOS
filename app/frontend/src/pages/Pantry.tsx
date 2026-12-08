import { Check } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api'
import PantryEditor from '../components/PantryEditor'
import { Button, ErrorBox, Spinner } from '../components/ui'
import { useSession } from '../session'

export default function Pantry() {
  const { user } = useSession()
  const nav = useNavigate()
  const [items, setItems] = useState<string[] | null>(null)
  const [initial, setInitial] = useState<string[]>([])
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (user) api.pantry(user.id).then((p) => { setItems(p.items); setInitial(p.items) }, (e) => setError(e.message))
  }, [user])

  if (!user) return null
  if (error) return <ErrorBox error={error} />
  if (!items) return <Spinner />

  const dirty = items.join('|') !== initial.join('|')
  const save = async () => {
    setSaving(true)
    try {
      await api.savePantry(user.id, items)
      nav('/home')
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="mx-auto max-w-3xl">
      <p className="eyebrow">Pantry</p>
      <h1 className="mt-2 text-4xl font-semibold sm:text-5xl">What's in your kitchen?</h1>
      <p className="mb-8 mt-3 text-lg text-ink-500">Recipes you can make right now get ranked higher, and we can suggest swaps for anything missing.</p>
      <div className="card p-6">
        <PantryEditor items={items} onChange={setItems} />
      </div>
      <div className="mt-6 flex items-center gap-4">
        <Button size="lg" onClick={save} loading={saving} disabled={!dirty} data-testid="save-pantry">
          <Check className="h-4 w-4" /> Save &amp; update my picks
        </Button>
        <span className="text-sm text-ink-500">{items.length} ingredient{items.length === 1 ? '' : 's'}{!dirty && ' · saved'}</span>
      </div>
    </div>
  )
}
