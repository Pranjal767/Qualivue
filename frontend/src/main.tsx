import React from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Menu, X, ScanLine, Wheat } from 'lucide-react'
import { MotionConfig } from 'framer-motion'
import { BrowserRouter, Link, NavLink, Route, Routes, useLocation } from 'react-router'
import '@fontsource-variable/dm-sans'
import './index.css'
import './publication.css'
import './portal.css'
import { Community, Reviewer } from './routes/community'

import { useWatchAuth, WatchAuth } from './lib/watch-api'

import { PhotoCredits } from '@/routes/photo-credits'
import { Home } from '@/routes/explore'
import { CoreSearch as SearchPage, CoreProduct } from '@/routes/core'
import { ProductPage } from '@/routes/product'
import { LabelPage } from '@/routes/label'
import { Loading } from '@/components/status'
import { buttonVariants } from '@/components/ui/primitives'

const queryClient = new QueryClient({ defaultOptions: { queries: { staleTime: 60_000, retry: false } } })
const FoodScannerPage = React.lazy(() => import('@/routes/scanner').then(module => ({ default: module.FoodScannerPage })))

function Layout() {
  const location = useLocation()
  const { session, signOut } = useWatchAuth()
  const [open, setOpen] = React.useState(false)
  React.useEffect(() => setOpen(false), [location])
  const main = React.useRef<HTMLElement>(null)
  const lastPath = React.useRef(location.pathname)
  React.useEffect(() => {
    if (location.pathname !== lastPath.current) {
      window.scrollTo(0, 0)
      main.current?.focus({ preventScroll: true })
      lastPath.current = location.pathname
    }
  }, [location.pathname])

  return (
    <>
      <a href="#main" className="skip-link">
        Skip to content
      </a>
      <header
        className="mast"
        onKeyDown={(event) => {
          if (open && event.key === 'Escape') {
            setOpen(false)
            event.currentTarget.querySelector<HTMLButtonElement>('.menu')?.focus()
          }
        }}
      >
        <div className="shell mast-inner">
          <Link to="/" className="wordmark">
            <Wheat aria-hidden="true" />
            Talk<span>4</span>Food
          </Link>
          <nav className={open ? 'opened' : ''} aria-label="Main navigation" id="navigation">
            {[
              ['/search', 'Food Products'],
              ['/community', 'Community Support'],
            ].map(([path, title]) => (
              <NavLink key={path} to={path}>
                {title}
              </NavLink>
            ))}
          </nav>
          <Link to="/scanner" className={buttonVariants({ className: 'report-action' })}>
            <ScanLine size={17} aria-hidden="true" />
            Food Scanner
          </Link>
          <button
            className="menu"
            aria-controls="navigation"
            aria-expanded={open}
            aria-label="Toggle navigation"
            onClick={() => setOpen(!open)}
          >
            {open ? <X /> : <Menu />}
          </button>
        </div>
      </header>
      <main ref={main} id="main" tabIndex={-1} className="flex-1 outline-none">
        <React.Suspense
          fallback={
            <div className="shell">
              <Loading />
            </div>
          }
        >
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/search" element={<SearchPage />} />
            <Route path="/scanner" element={<FoodScannerPage />} />
            <Route path="/label" element={<LabelPage />} />
            <Route path="/catalog/:id" element={<ProductPage />} />
            <Route path="/core/:code" element={<CoreProduct />} />
            <Route path="/products/:code" element={<CoreProduct />} />
            <Route path="/community/:section?" element={<Community />} />
            <Route path="/review" element={<Reviewer />} />
            <Route path="/photo-credits" element={<PhotoCredits />} />
            <Route
              path="*"
              element={
                <div className="shell page">
                  <h1>Page unavailable</h1>
                  <Link to="/" className="text-link">
                    Return home
                  </Link>
                </div>
              }
            />
          </Routes>
        </React.Suspense>
      </main>
      <footer className="site-footer">
        <div className="shell flex flex-wrap items-center justify-between gap-3 py-5 text-sm text-muted-foreground">
          <Link to="/" className="wordmark">
            Talk<span>4</span>Food
          </Link>
          <Link to="/review">Reviewer access</Link>
          <Link to="/photo-credits">Photo credits</Link>
          {session && <button type="button" className="text-link" onClick={signOut}>Sign out</button>}
        </div>
      </footer>
    </>
  )
}

createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <MotionConfig reducedMotion="user">
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <WatchAuth><Layout /></WatchAuth>
        </BrowserRouter>
      </QueryClientProvider>
    </MotionConfig>
  </React.StrictMode>,
)
