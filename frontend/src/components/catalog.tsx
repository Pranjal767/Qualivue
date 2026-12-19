import { Apple, ArrowRight, Cookie, CupSoda, Package, Wheat, Milk, Droplets, Flower2, Beef, Layers } from 'lucide-react'
import { Link } from 'react-router'
import catalogueImages from '@/lib/catalogue-images.json'
import { useState } from 'react'
import { categories, type Product } from '@/lib/api'
import { Card } from '@/components/ui/primitives'

export const categoryIcons = {
  cereals: Wheat, biscuits: Cookie, snacks: Apple, beverages: CupSoda,
}
const productCategoryIcons: Record<string, typeof Wheat> = { ...categoryIcons, dairy: Milk, sweeteners: Droplets, spices: Flower2,
  'edible-oils': Droplets, grains: Wheat, 'grains-and-flours': Wheat,
  'pulses-and-flours': Layers, pulses: Layers, 'animal-products': Beef, bakery: Wheat, staples: Wheat, 'packaged-foods': Package }

export function ProductImage({ product, className = '' }: { product: Product; className?: string }) {
  const photo = product.source === 'talk4food_research' && product.product_code
    ? (catalogueImages as Record<string, { src: string; caption: string }>)[product.product_code] : undefined
  const src = product.image_url || photo?.src
  const [failedSource, setFailedSource] = useState<string | null>(null)
  const failed = failedSource === src
  const Icon = product.category ? productCategoryIcons[product.category] ?? Package : Package
  return (
    <div role="img" aria-label={src && !failed ? product.name + (photo ? " (illustrative photograph)" : "") : (product.category_name || product.category || 'Product') + ' image unavailable'} className={'product-image product-' + (product.category ?? 'other') + ' ' + className}>
      {src && !failed
        ? <img src={src} alt="" width={960} height={720} loading="lazy" decoding="async" onError={() => setFailedSource(src ?? null)} />
        : <Icon aria-hidden="true" strokeWidth={1.45} />}
    </div>
  )
}

export function ProductCard({ product }: { product: Product }) {
  if (product.source === 'talk4food_research') {
    const counts = product.standard_count == null || product.evidence_count == null ? 'Research catalogue'
      : product.standard_count || product.evidence_count
        ? [product.standard_count && product.standard_count + (product.standard_count === 1 ? ' standard' : ' standards'),
          product.evidence_count && product.evidence_count + (product.evidence_count === 1 ? ' evidence record' : ' evidence records')].filter(Boolean).join(' · ')
        : 'Research data not available'
    return <Link className="research-tile" to={'/products/' + (product.product_code || product.id)}>
      <ProductImage product={product} /><span>{product.category_name || product.category}</span>
      <h3>{product.name}</h3>
      <small>{counts}</small><ArrowRight size={19} aria-hidden="true"/>
    </Link>
  }
  return (
    <Link to={'/products/' + (product.product_code || product.id)} className="group block rounded-2xl">
      <Card className="flex h-full flex-col overflow-hidden transition-colors group-hover:border-primary">
        <ProductImage product={product} />
        <div className="flex flex-1 flex-col gap-2 p-5">
          <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
            <span>{product.brand || 'Brand unavailable'}</span>
            {product.source === 'demo' ? <span className="pill">Demo</span>

                : product.market?.country_tags.includes('en:india')
                ? <span className="pill" title="Country of sale reported by Open Food Facts">India market · OFF reported</span>
                : <span className="pill">{product.market ? 'Global fallback' : 'Global fallback · market unknown'}</span>}
          </div>
          <h3 className="text-lg font-bold leading-tight">{product.name}</h3>
          <p className="text-sm text-muted-foreground">
            {product.variant || product.category_name || categories.find(item => item.slug === product.category)?.name || 'Pack details unavailable'}
          </p>
          <div className="mt-auto flex items-center justify-between gap-2 pt-2 text-sm font-semibold text-primary">
            <span>View investigation</span>
            <ArrowRight size={16} aria-hidden="true" className="transition-transform group-hover:translate-x-0.5" />
          </div>
        </div>
      </Card>
    </Link>
  )
}
