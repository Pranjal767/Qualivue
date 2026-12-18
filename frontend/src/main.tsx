import React from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { ArrowUpRight, ScanLine, Search, Sprout } from 'lucide-react'
import { MotionConfig } from 'framer-motion'
import { BrowserRouter, Link, NavLink, Route, Routes, useLocation } from 'react-router'
import '@fontsource-variable/dm-sans'
import './index.css'
import { Home, SearchPage } from '@/routes/explore'
import { Loading } from '@/components/status'
import { buttonVariants } from '@/components/ui/primitives'

const ProductPage = React.lazy(() => import('@/routes/product').then(module => ({ default: module.ProductPage })))
const LabelPage = React.lazy(() => import('@/routes/label').then(module => ({ default: module.LabelPage })))

const queryClient = new QueryClient({ defaultOptions: { queries: { staleTime: 60_000, retry: false } } })

function Layout() {
  const location = useLocation()
  const main = React.useRef<HTMLElement>(null)
  const lastPath = React.useRef(location.pathname)
  React.useEffect(() => {
    if (location.pathname !== lastPath.current) {
      window.scrollTo(0, 0)
      main.current?.focus({ preventScroll: true })
      lastPath.current = location.pathname
    }
  }, [location.pathname])

  return <>
    <a href="#main" className="skip-link">Skip to content</a>
    <header className="site-header">
      <div className="shell flex min-h-[72px] items-center justify-between gap-2 py-2">
        <Link to="/" className="brand">
          <span className="brand-mark"><Sprout size={22} aria-hidden="true" /></span>Quali<span>Vue</span>
        </Link>
        <nav aria-label="Main navigation" className="flex items-center gap-1 sm:gap-3">
          <NavLink to="/search" className="nav-link"><Search className="hidden min-[420px]:block" size={17} aria-hidden="true" />Explore</NavLink>
          <NavLink to="/label" className={buttonVariants({ className: 'px-3 sm:px-4' })}>
            <ScanLine size={18} aria-hidden="true" />Scan label
          </NavLink>
        </nav>
      </div>
    </header>
    <main ref={main} id="main" tabIndex={-1} className="flex-1 outline-none">
      <React.Suspense fallback={<div className="shell"><Loading /></div>}>
        <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/search" element={<SearchPage />} />
        <Route path="/products/:id" element={<ProductPage />} />
        <Route path="/label" element={<LabelPage />} />
        <Route path="*" element={<div className="shell page"><h1>Page unavailable</h1><Link to="/" className="text-link">Return home</Link></div>} />
        </Routes>
      </React.Suspense>
    </main>
    <footer className="site-footer">
      <div className="shell flex flex-wrap items-center justify-between gap-3 py-5 text-sm text-muted-foreground">
        <span>QualiVue · Food label insights</span>
        <a href="https://world.openfoodfacts.org/" className="text-link inline-flex items-center gap-1">
          Product data from Open Food Facts <ArrowUpRight size={13} aria-hidden="true" />
        </a>
      </div>
    </footer>
  </>
}

createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <MotionConfig reducedMotion="user">
      <QueryClientProvider client={queryClient}>
        <BrowserRouter><Layout /></BrowserRouter>
      </QueryClientProvider>
    </MotionConfig>
  </React.StrictMode>,
)
