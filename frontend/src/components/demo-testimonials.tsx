const testimonials = [
  {
    name: 'Aditi Sharma',
    location: 'Kalyan West, Maharashtra',
    product: 'Packaged toned milk',
    quote: 'I noticed an unusual sour smell before the expiry date. I documented the batch details and submitted the observation for review.',
    outcome: 'Under review',
  },
  {
    name: 'Neha Kulkarni',
    location: 'Thane West, Maharashtra',
    product: 'Packaged honey',
    quote: 'The bottle arrived with a loose cap and leakage. The report was handled as a packaging complaint, not an adulteration finding.',
    outcome: 'Packaging complaint',
  },
  {
    name: 'Sameer Deshmukh',
    location: 'Mumbai, Maharashtra',
    product: 'Loose red chilli powder',
    quote: 'I recorded a simple screening observation and shared it with the community. I understand that a home check alone cannot confirm adulteration.',
    outcome: 'More information required',
  },
] as const

export function DemoTestimonials() {
  return (
    <section className="my-8" aria-labelledby="community-stories-title">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="kicker">Community experiences</p>
          <h2 id="community-stories-title" className="editor">How reports are handled</h2>
        </div>
        <span className="rounded-full border px-3 py-1 text-xs font-semibold tracking-wide">DEMO DATA</span>
      </div>
      <p className="mb-5 text-sm text-muted-foreground">
        These are fictional examples for demonstrating the reporting workflow. They are not real users,
        verified testimonials, or confirmed food-safety incidents.
      </p>
      <div className="grid gap-4 md:grid-cols-3">
        {testimonials.map((item) => (
          <article key={item.name} className="rounded-xl border p-5">
            <div className="mb-3 flex items-center gap-3">
              <div aria-hidden="true" className="grid size-10 shrink-0 place-items-center rounded-full bg-muted font-semibold">
                {item.name.split(' ').map((part) => part[0]).join('')}
              </div>
              <div>
                <h3 className="font-semibold">{item.name}</h3>
                <p className="text-xs text-muted-foreground">{item.location}</p>
              </div>
            </div>
            <p className="mb-4 text-sm leading-relaxed">“{item.quote}”</p>
            <div className="border-t pt-3 text-xs">
              <p className="font-semibold">{item.product}</p>
              <p className="mt-1 text-muted-foreground">Example status: {item.outcome}</p>
              <p className="mt-2 font-semibold tracking-wide">FICTIONAL DEMO</p>
            </div>
          </article>
        ))}
      </div>
    </section>
  )
}
