import { Compass, Heart, House, LogOut, ShoppingBasket, User } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useSession } from '../session'
import { Logo } from './ui'

const NAV = [
  { to: '/home', label: 'Home', icon: House },
  { to: '/explore', label: 'Explore', icon: Compass },
  { to: '/pantry', label: 'Pantry', icon: ShoppingBasket },
  { to: '/saved', label: 'Saved', icon: Heart },
]

/** Signed-in app shell: top bar on desktop, floating tab bar on mobile. */
export default function Layout() {
  const { user } = useSession()
  return (
    <div className="min-h-screen pb-28 md:pb-0">
      <header className="sticky top-0 z-30 border-b border-cream-200/80 bg-cream-100/85 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center gap-6 px-5">
          <Logo to="/home" />
          <nav className="hidden items-center gap-1 md:flex" aria-label="Main">
            {NAV.map(({ to, label }) => (
              <NavLink key={to} to={to}
                className={({ isActive }) =>
                  `rounded-full px-4 py-2 text-sm font-semibold transition ${
                    isActive ? 'bg-honey-300 text-ink-900' : 'text-ink-500 hover:bg-cream-200 hover:text-ink-900'
                  }`}>
                {label}
              </NavLink>
            ))}
          </nav>
          {user && <UserMenu />}
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-5 py-8 md:py-10">
        <Outlet />
      </main>

      <nav aria-label="Tabs"
        className="fixed inset-x-4 bottom-4 z-30 flex justify-around rounded-[2rem] border border-cream-200 bg-cream-50/95 px-2 py-2 shadow-lift backdrop-blur md:hidden">
        {[...NAV.filter((n) => n.to !== '/pantry'), { to: '/profile', label: 'Profile', icon: User }].map(({ to, label, icon: Icon }) => (
          <NavLink key={to} to={to}
            className={({ isActive }) =>
              `flex w-16 flex-col items-center gap-0.5 rounded-3xl py-2 text-[11px] font-semibold transition ${
                isActive ? 'bg-honey-300 text-ink-900 shadow-soft' : 'text-ink-500'
              }`}>
            <Icon className="h-5 w-5" strokeWidth={1.75} />
            {label}
          </NavLink>
        ))}
      </nav>
    </div>
  )
}

function UserMenu() {
  const { user, signOut } = useSession()
  const nav = useNavigate()
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const close = (e: MouseEvent) => ref.current && !ref.current.contains(e.target as Node) && setOpen(false)
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])

  if (!user) return null
  const initial = user.display_name.trim()[0]?.toUpperCase() ?? '?'

  return (
    <div ref={ref} className="relative ml-auto">
      <button onClick={() => setOpen((o) => !o)} aria-haspopup="menu" aria-expanded={open} data-testid="user-menu"
        className="flex items-center gap-2.5 rounded-full border border-cream-200 bg-cream-50 py-1 pl-1 pr-3 shadow-soft transition hover:border-honey-300">
        <span className="flex h-8 w-8 items-center justify-center rounded-full bg-ink-900 font-display text-sm text-honey-300">{initial}</span>
        <span className="hidden text-sm font-semibold sm:inline" data-testid="current-user">{user.display_name}</span>
      </button>
      {open && (
        <div role="menu" className="animate-fade-up absolute right-0 mt-2 w-60 rounded-2xl border border-cream-200 bg-cream-50 p-2 shadow-lift">
          <div className="px-3 py-2">
            <p className="font-semibold">{user.display_name}</p>
            <p className="truncate text-xs text-ink-500">{user.email ?? 'Demo account'}</p>
          </div>
          <div className="my-1 h-px bg-cream-200" />
          <button role="menuitem" onClick={() => { setOpen(false); nav('/profile') }}
            className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-sm hover:bg-cream-200">
            <User className="h-4 w-4" /> Profile &amp; preferences
          </button>
          <button role="menuitem" onClick={() => { setOpen(false); nav('/pantry') }}
            className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-sm hover:bg-cream-200 md:hidden">
            <ShoppingBasket className="h-4 w-4" /> My pantry
          </button>
          <button role="menuitem" data-testid="sign-out" onClick={() => signOut()}
            className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-sm text-red-700 hover:bg-red-50">
            <LogOut className="h-4 w-4" /> Sign out
          </button>
        </div>
      )}
    </div>
  )
}
