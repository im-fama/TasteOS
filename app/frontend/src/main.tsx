import { StrictMode, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import Layout from './components/Layout'
import './index.css'
import { Login, Signup } from './pages/Auth'
import Explore from './pages/Explore'
import Home from './pages/Home'
import Landing from './pages/Landing'
import Onboarding from './pages/Onboarding'
import Pantry from './pages/Pantry'
import ProfilePage from './pages/ProfilePage'
import RecipePage from './pages/RecipePage'
import Saved from './pages/Saved'
import { SessionProvider, useSession } from './session'

/** Signed-in (and onboarded) users only. */
function Private({ children, needsOnboarding = true }: { children: ReactNode; needsOnboarding?: boolean }) {
  const { user, signedOut } = useSession()
  const location = useLocation()
  if (!user) return signedOut ? <Navigate to="/" replace /> : <Navigate to="/login" replace state={{ from: location.pathname }} />
  if (needsOnboarding && !user.onboarded) return <Navigate to="/onboarding" replace />
  return <>{children}</>
}

/** Public pages bounce signed-in users into the app. */
function PublicOnly({ children }: { children: ReactNode }) {
  const { user } = useSession()
  if (user) return <Navigate to={user.onboarded ? '/home' : '/onboarding'} replace />
  return <>{children}</>
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <SessionProvider>
      <BrowserRouter>
        <Routes>
          <Route index element={<PublicOnly><Landing /></PublicOnly>} />
          <Route path="login" element={<PublicOnly><Login /></PublicOnly>} />
          <Route path="signup" element={<PublicOnly><Signup /></PublicOnly>} />
          <Route path="onboarding" element={<Private needsOnboarding={false}><Onboarding /></Private>} />
          <Route element={<Private><Layout /></Private>}>
            <Route path="home" element={<Home />} />
            <Route path="explore" element={<Explore />} />
            <Route path="saved" element={<Saved />} />
            <Route path="pantry" element={<Pantry />} />
            <Route path="profile" element={<ProfilePage />} />
            <Route path="recipes/:id" element={<RecipePage />} />
          </Route>
          <Route path="feed" element={<Navigate to="/home" replace />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </SessionProvider>
  </StrictMode>,
)
