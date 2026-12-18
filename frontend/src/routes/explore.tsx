import { useQuery } from '@tanstack/react-query'
import { ArrowDown, ArrowLeft, ArrowRight, ScanLine, Search, ShieldCheck, Sparkles, Wheat } from 'lucide-react'
import { motion, useReducedMotion } from 'framer-motion'
import { useState, type FormEvent } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { api, categories } from '@/lib/api'
import { categoryIcons, ProductCard } from '@/components/catalog'
import { Loading, ErrorNotice, Empty } from '@/components/status'
import { Button, Card, Input, buttonVariants } from '@/components/ui/primitives'
import { Stars } from '@/components/stars'

const demoSearch = '/search?q=maple+oat+crunch&catalog=demo'

function HeroSearch() {
  const [query, setQuery] = useState('')
  const navigate = useNavigate()

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const trimmed = query.trim()
    if (trimmed.length >= 2) navigate('/search?' + new URLSearchParams({ q: trimmed }))
  }

  return <form onSubmit={submit} role="search" className="hero-search">
    <label htmlFor="home-q" className="sr-only">Search products, brands or barcodes</label>
    <Search size={20} aria-hidden="true" className="text-primary" />
    <input id="home-q" type="search" required minLength={2} maxLength={80} value={query} onChange={event => setQuery(event.target.value)}
      placeholder="Find a product" />
    <Button type="submit" disabled={query.trim().length < 2}>Search <ArrowRight size={16} aria-hidden="true" /></Button>
  </form>
}

export function Home() {
  const reduceMotion = useReducedMotion()
  return <div className="shell home">
    <section className="hero">
      <div className="hero-content">
        <h1>Know what’s<br className="hidden sm:block" /> <em>in your food.</em></h1>
        <p>Look up packaged foods or scan a label to see how it scores, what’s inside, and what you could try instead.</p>
        <HeroSearch />
        <div className="flex flex-wrap gap-x-5 gap-y-3">
          <Link to="/label" className="text-link"><ScanLine size={17} aria-hidden="true" />Scan a label</Link>
          <Link to={demoSearch} className="text-link secondary"><ArrowDown size={16} aria-hidden="true" />Try a demo product</Link>
        </div>
      </div>
      <motion.div initial={reduceMotion ? false : { opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.35 }} className="hero-report">
        <div className="hero-orbit orbit-one" aria-hidden="true" />
        <div className="hero-orbit orbit-two" aria-hidden="true" />
        <div className="preview">
          <div className="flex items-center gap-3">
            <div className="preview-icon"><Wheat size={26} strokeWidth={1.55} aria-hidden="true" /></div>
            <div><p className="text-xs font-semibold text-muted-foreground">Sample report · Field &amp; Spoon</p><p className="text-lg font-bold">Maple Oat Crunch</p></div>
          </div>
          <div className="preview-rating"><span className="text-sm font-bold">QualiVue rating</span><Stars rating={2} /></div>
          <div className="preview-nutrition">
            <div><span>Total sugars</span><strong>21 g</strong></div>
            <div><span>Saturated fat</span><strong>3 g</strong></div>
            <div><span>Sodium</span><strong>280 mg</strong></div>
          </div>
          <p className="flex items-center gap-2 text-xs font-medium text-muted-foreground"><ShieldCheck size={15} aria-hidden="true" />Nutrition values per 100 g</p>
        </div>
      </motion.div>
    </section>

    <section className="home-categories" aria-labelledby="categories-heading">
      <div className="section-heading">
        <div><h2 id="categories-heading">Browse by category</h2><p>Explore foods you buy often.</p></div>
        <Link to="/search" className="text-link">Explore catalog <ArrowRight size={16} aria-hidden="true" /></Link>
      </div>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {categories.map(category => {
          const Icon = categoryIcons[category.slug]
          return <Link key={category.slug} to={'/search?category=' + category.slug} className="group rounded-2xl">
            <Card className="category-card group-hover:border-primary">
              <span className={'category-icon product-' + category.slug}><Icon size={23} aria-hidden="true" /></span>
              <span className="font-bold">{category.name}</span>
              <ArrowRight size={17} className="ml-auto hidden shrink-0 text-primary sm:block" aria-hidden="true" />
            </Card>
          </Link>
        })}
      </div>
    </section>

    <section className="upload-banner">
      <span className="banner-icon"><Sparkles size={22} aria-hidden="true" /></span>
      <div className="flex-1"><h2 className="text-xl font-bold">Have a package in front of you?</h2><p className="text-sm text-muted-foreground">Upload a clear label photo or enter its values.</p></div>
      <Link to="/label" className={buttonVariants({ variant: 'outline' })}>Analyze a label <ArrowRight size={17} aria-hidden="true" /></Link>
    </section>
  </div>
}

export function SearchPage() {
  const [params, setParams] = useSearchParams()
  const q = params.get('q') || ''
  const category = params.get('category') || ''
  const brand = params.get('brand') || ''
  const page = Math.max(1, Number(params.get('page')) || 1)
  const valid = q.trim().length >= 2 || Boolean(category)

  const query = useQuery({
    queryKey: ['products', params.toString()],
    queryFn: ({ signal }) => api.products(params.toString(), signal),
    enabled: valid,
  })

  const brands = [...new Set(query.data?.items.flatMap(product => product.brand ? [product.brand] : []))].sort()

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const next = new URLSearchParams()
    for (const key of ['q', 'category', 'brand']) {
      const value = String(data.get(key) ?? '').trim()
      if (value) next.set(key, value)
    }
    setParams(next)
  }

  function move(nextPage: number) {
    const next = new URLSearchParams(params)
    next.set('page', String(nextPage))
    setParams(next)
  }

  return <div className="shell page">
    <Link to="/" className="text-link secondary"><ArrowLeft size={16} aria-hidden="true" />Home</Link>
    <h1 className="mt-5">Explore the catalog</h1>
    <p className="intro">Find a product by name, brand, category or barcode.</p>
    <Card className="my-7 p-4 sm:p-5">
      <form key={[q, category, brand].join('|')} onSubmit={search} role="search" className="search-filters">
        <label className="form-label">Product or barcode<Input name="q" type="search" defaultValue={q} maxLength={80} placeholder="e.g. rolled oats" /></label>
        <label className="form-label">Category<select className="field" name="category" defaultValue={category}>
          <option value="">All categories</option>{categories.map(item => <option value={item.slug} key={item.slug}>{item.name}</option>)}
        </select></label>
        <label className="form-label">Brand filter<Input name="brand" list="catalog-brands" defaultValue={brand} maxLength={160} placeholder="Any brand" />
          <datalist id="catalog-brands">{brands.map(item => <option value={item} key={item} />)}</datalist>
        </label>
        <Button type="submit"><Search size={17} aria-hidden="true" />Search</Button>
      </form>
    </Card>
    {!valid && <div className="flex flex-wrap gap-2">
      {categories.map(item => <Link key={item.slug} to={'/search?category=' + item.slug} className={buttonVariants({ variant: 'outline' })}>{item.name}</Link>)}
      <Link to={demoSearch} className={buttonVariants({ variant: 'outline' })}>Try a demo product</Link>
    </div>}
    {query.isLoading && <Loading label="Searching the catalog…" />}
    {query.isError && <ErrorNotice message={query.error.message} retry={() => void query.refetch()} />}
    {query.data && <>
      <div className="section-heading mb-4">
        <div>
          <h2>{q ? 'Results for “' + q + '”' : categories.find(item => item.slug === category)?.name || 'Products'}</h2>
          <p role="status">{query.data.items.length} {query.data.items.length === 1 ? 'result' : 'results'}{page > 1 ? ' on page ' + page : ''} · {query.data.catalog_mode === 'live' ? 'Open Food Facts' : 'Saved catalog and demo products'}</p>
        </div>
        {query.data.catalog_mode === 'cached' && page > 1 && <Link to={'/search?' + new URLSearchParams(
          [...params].filter(([key]) => key !== 'page'),
        )} className="text-link">Return to page 1</Link>}
      </div>
      {query.data.india_search_available === false && <p className="mb-4 text-sm text-muted-foreground">
        The India market search is temporarily unavailable. Showing global fallback results.
      </p>}
      {query.data.items.length === 0
        ? <Empty title="No matching products" detail="Try a different term, remove a filter, or analyze the label directly." />
        : <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {query.data.items.map(product => <ProductCard key={product.id} product={product} />)}
        </div>}
      {(page > 1 || query.data.has_more) && <div className="mt-6 flex items-center gap-3">
        <Button variant="outline" disabled={page <= 1} onClick={() => move(page - 1)}><ArrowLeft size={16} aria-hidden="true" />Previous</Button>
        <Button variant="outline" disabled={!query.data.has_more || page >= 100} onClick={() => move(page + 1)}>Next<ArrowRight size={16} aria-hidden="true" /></Button>
      </div>}
    </>}
  </div>
}
