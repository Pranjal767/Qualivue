import photos from '@/lib/catalogue-images.json'
import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, ScanLine } from 'lucide-react'
import { Link, useParams } from 'react-router'
import { api, categories } from '@/lib/api'
import { ProductImage } from '@/components/catalog'
import { Report } from '@/components/report'
import { ErrorNotice, Loading } from '@/components/status'
import { buttonVariants } from '@/components/ui/primitives'

export function ProductPage() {
  const { id = '' } = useParams()
  const query = useQuery({
    queryKey: ['archive-product', id],
    queryFn: ({ signal }) => api.archiveProduct(id, signal),
  })

  return <div className="shell page">
    <Link to={query.data?.product.category ? '/search?category=' + query.data.product.category : '/search'} className="text-link secondary">
      <ArrowLeft size={16} aria-hidden="true" />Explore products
    </Link>
    {query.isLoading && <Loading label="Loading product report…" />}
    {query.isError && <div className="mt-5"><ErrorNotice message={query.error.message} retry={() => void query.refetch()} /></div>}
    {query.data && <div key={id}>
      <div className="product-heading">
        <ProductImage product={query.data.product} />
        <div className="min-w-0 flex-1">
          <div className="mb-2 flex flex-wrap items-center gap-2 text-sm font-medium text-muted-foreground">
            {query.data.product.source !== 'talk4food_research' && <span>{query.data.product.brand || 'Brand unavailable'}</span>}
            <span className="pill">
              {query.data.product.source === 'demo'
                ? 'Fictional demo product'
                : query.data.product.source === 'talk4food_research'
                  ? 'Talk4Food research catalogue'
                  : 'Open Food Facts'}
            </span>
          </div>
          <h1>{query.data.product.name}</h1>
          <p className="mt-2 text-muted-foreground">
            {[query.data.product.variant, query.data.product.category_name || categories.find(category => category.slug === query.data.product.category)?.name].filter(Boolean).join(' · ')}
          </p>
        </div>
        <Link to="/label" className={buttonVariants({ variant: 'outline' })}><ScanLine size={18} aria-hidden="true" />Check a label</Link>
      </div>
      {query.data.product.source === 'talk4food_research' && <p className="photo-caption">
        {(photos as Record<string, { caption: string }>)[query.data.product.product_code ?? '']?.caption || 'Illustrative food photograph'}. Packaging shown does not identify a tested brand or batch. <Link className="text-link" to={'/photo-credits#' + query.data.product.product_code}>Photo credit</Link>
      </p>}
      <Report
        code={query.data.product.product_code ?? undefined} categoryName={query.data.product.category_name}
        category={query.data.product.category}
        productName={query.data.product.name}
        assessment={query.data.assessment}
        claimInput={{ product_id: query.data.product.id }}
        research={query.data.product.source === 'talk4food_research' ? query.data.research : undefined}
      />
    </div>}
  </div>
}
