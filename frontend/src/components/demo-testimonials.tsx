import { ArrowRight } from 'lucide-react'
import { Link } from 'react-router'

const stories = [
  {
    type: 'Consumer observation',
    product: 'Packaged milk',
    quote: 'A change in smell before the expiry date is recorded with the pack, receipt, and batch details.',
    outcome: 'Describe the observation and keep the package details available for follow-up.',
  },
  {
    type: 'Packaging concern',
    product: 'Packaged honey',
    quote: 'A loose cap and leakage are reported as packaging issues, without calling the food adulterated.',
    outcome: 'Photograph the seal and label, and note where and when it was purchased.',
  },
  {
    type: 'Seller observation',
    product: 'Loose spice',
    quote: 'A buyer notices an unusual texture in a purchase and records what they saw without guessing its cause.',
    outcome: 'Name the seller and locality, then describe the observation plainly.',
  },
  {
    type: 'Test result',
    product: 'Edible oil',
    quote: 'A rapid screening result is treated as preliminary and referred for proper laboratory testing.',
    outcome: 'Do not present a home or rapid test as an official finding.',
  },
  {
    type: 'Evidence review',
    product: 'Ground spice',
    quote: 'A report is reviewed against its evidence, without extending a finding to other products or batches.',
    outcome: 'Keep the product, batch, and evidence specific to the report.',
  },
] as const

export function CommunityStories() {
  return (
    <section className="my-8" aria-labelledby="community-stories-title">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="kicker">Illustrative examples</p>
          <h2 id="community-stories-title" className="editor">Community stories</h2>
        </div>
        <Link className="text-link" to="/community/submit">Share a report <ArrowRight size={15} aria-hidden="true" /></Link>
      </div>
      <p className="mb-5 text-sm text-muted-foreground">
        These are fictional workflow examples, not real users or verified incidents. They are not testimonials;
        real participant quotes need the contributor’s permission before publication.
      </p>
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {stories.map((item) => (
          <article key={item.type} className="rounded-xl border bg-white p-5">
            <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-primary">{item.type}</p>
            <p className="my-4 text-sm leading-relaxed">“{item.quote}”</p>
            <div className="border-t pt-3 text-xs">
              <p className="font-semibold">{item.product}</p>
              <p className="mt-1 text-muted-foreground">Example next step: {item.outcome}</p>
            </div>
          </article>
        ))}
      </div>
    </section>
  )
}
