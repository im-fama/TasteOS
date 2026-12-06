import { Plus } from 'lucide-react'
import { TagInput } from './ui'

const QUICK_ADD = [
  'onion', 'garlic', 'tomato', 'rice', 'pasta', 'egg', 'chickpeas', 'lentils', 'potato', 'spinach',
  'chicken breast', 'olive oil', 'lemon', 'avocado', 'black beans', 'coconut milk', 'cheddar', 'butter', 'ginger', 'lime',
]

export default function PantryEditor({ items, onChange }: { items: string[]; onChange: (v: string[]) => void }) {
  const quick = QUICK_ADD.filter((q) => !items.includes(q))
  return (
    <div>
      <TagInput value={items} onChange={onChange} testId="pantry-input" placeholder="Type an ingredient and press Enter…" />
      {quick.length > 0 && (
        <div className="mt-5">
          <p className="label">Popular staples</p>
          <div className="flex flex-wrap gap-2">
            {quick.map((q) => (
              <button key={q} type="button" onClick={() => onChange([...items, q])}
                className="inline-flex items-center gap-1 rounded-full border border-dashed border-cream-400 px-3 py-1.5 text-sm text-ink-700 transition hover:border-solid hover:border-honey-300 hover:bg-honey-50">
                <Plus className="h-3.5 w-3.5" /> {q}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
