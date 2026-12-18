import { Apple, ArrowRight, Cookie, CupSoda, Package, Wheat } from 'lucide-react'
import { Link } from 'react-router'
import { useState } from 'react'
import { categories, type Product } from '@/lib/api'
import { Card } from '@/components/ui/primitives'

export const categoryIcons = {
  cereals: Wheat, biscuits: Cookie, snacks: Apple, beverages: CupSoda,
}

export function ProductImage({ product, className = '' }: { product: Product; className?: string }) {
  const [failed, setFailed] = useState(false)
  const Icon = product.category ? categoryIcons[product.category] : Package
  return (
    <div className={'product-image product-' + (product.category ?? 'other') + ' ' + className}>
      {product.image_url && !failed
        ? <img src={product.image_url} alt="" loading="lazy" onError={() => setFailed(true)} />
        : <Icon aria-hidden="true" strokeWidth={1.45} />}
    </div>
  )
}

export function ProductCard({ product, stars }: { product: Product; stars?: number }) {
  return (
    <Link to={'/products/' + product.id} className="group block rounded-2xl">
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
            {product.variant || categories.find(item => item.slug === product.category)?.name || 'Pack details unavailable'}
          </p>
          <div className="mt-auto flex items-center justify-between gap-2 pt-2 text-sm font-semibold text-primary">
            <span>{stars ? stars + '/5 QualiVue rating' : 'View report'}</span>
            <ArrowRight size={16} aria-hidden="true" className="transition-transform group-hover:translate-x-0.5" />
          </div>
        </div>
      </Card>
    </Link>
  )
}
