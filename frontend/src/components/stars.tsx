import { Star } from 'lucide-react'

export function Stars({ rating }: { rating: number }) {
  return <span className="stars" role="img" aria-label={rating + ' out of 5 stars'}>
    {[1, 2, 3, 4, 5].map(star => <Star key={star} size={18} aria-hidden="true"
      className={star <= rating ? 'filled-star' : 'empty-star'} />)}
  </span>
}
