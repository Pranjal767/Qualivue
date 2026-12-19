import { useState } from 'react'
import { ArrowBigUp } from 'lucide-react'

const testimonials = [
  {
    type: 'Consumer observation',
    name: 'Consumer report example',
    location: 'Pune, Maharashtra',
    product: 'Packaged milk',
    quote: 'A consumer recorded a change in smell before expiry and kept the pack, receipt and batch details for follow-up.',
    outcome: 'Review submitted',
    image: 'https://images.unsplash.com/photo-1589156280159-27698a70f9e?auto=format&fit=crop&w=320&q=82',
  },
  {
    type: 'Packaging complaint',
    name: 'Packaging report example',
    location: 'Thane, Maharashtra',
    product: 'Packaged honey',
    quote: 'A loose cap and leakage were documented. The report was kept as a packaging concern, not as proof of adulteration.',
    outcome: 'Packaging complaint',
    image: 'https://images.unsplash.com/photo-1506794778202-cad84cf45f1d?auto=format&fit=crop&w=320&q=82',
  },
  {
    type: 'Market seller observation',
    name: 'Seller report example',
    location: 'Jaipur, Rajasthan',
    product: 'Loose spice',
    quote: 'A shopkeeper reported inconsistent texture across a delivered lot and retained a sample and supplier details.',
    outcome: 'Source verification',
    image: 'https://images.unsplash.com/photo-1560250097-0b93528c311a?auto=format&fit=crop&w=320&q=82',
  },
  {
    type: 'Laboratory referral',
    name: 'Lab referral example',
    location: 'Bengaluru, Karnataka',
    product: 'Edible oil',
    quote: 'An unusual result from a rapid screening exercise was referred for accredited laboratory testing rather than treated as conclusive.',
    outcome: 'Laboratory referral',
    image: 'https://images.unsplash.com/photo-1531123897727-8f129e1688ce?auto=format&fit=crop&w=320&q=82',
  },
  {
    type: 'Community verification',
    name: 'Community report example',
    location: 'Kolkata, West Bengal',
    product: 'Ground spice',
    quote: 'A community volunteer checked the published evidence and advised the reporter not to infer a product-level verdict from a single observation.',
    outcome: 'Evidence check',
    image: 'https://images.unsplash.com/photo-1544005313-94ddf0286df2?auto=format&fit=crop&w=320&q=82',
  },
] as const

export function DemoTestimonials() {
  const [upvotes, setUpvotes] = useState<Record<string, number>>({})

  function upvote(type: string) {
    setUpvotes((current) => ({ ...current, [type]: (current[type] ?? 0) + 1 }))
  }

  return (
    <section className="my-8" aria-labelledby="community-stories-title">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="kicker">Community experience types</p>
          <h2 id="community-stories-title" className="editor">How reports are handled</h2>
        </div>
        <span className="rounded-full border px-3 py-1 text-xs font-semibold tracking-wide">ILLUSTRATIVE DATA</span>
      </div>
      <p className="mb-5 text-sm text-muted-foreground">
        These are fictional workflow examples, not real users or verified incidents. Portraits are illustrative
        Indian-context stock images and are not photographs of the named examples.
      </p>
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {testimonials.map((item) => (
          <article key={item.type} className="overflow-hidden rounded-xl border">
            <img
              src={item.image}
              alt=""
              loading="lazy"
              className="h-44 w-full object-cover"
            />
            <div className="p-5">
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-primary">{item.type}</p>
              <h3 className="font-semibold">{item.name}</h3>
              <p className="text-xs text-muted-foreground">{item.location}</p>
              <p className="my-4 text-sm leading-relaxed">“{item.quote}”</p>
              <div className="border-t pt-3 text-xs">
                <p className="font-semibold">{item.product}</p>
                <p className="mt-1 text-muted-foreground">Example status: {item.outcome}</p>
              </div>
              <button
                type="button"
                className="mt-4 inline-flex items-center gap-2 rounded-full border px-3 py-2 text-sm font-semibold"
                onClick={() => upvote(item.type)}
                aria-label={`Upvote ${item.type} example`}
              >
                <ArrowBigUp size={18} aria-hidden="true" />
                Helpful {upvotes[item.type] ?? 0}
              </button>
            </div>
          </article>
        ))}
      </div>
    </section>
  )
}
