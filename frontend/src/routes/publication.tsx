import { Link, useParams } from 'react-router'
import { ArrowUpRight } from 'lucide-react'
import { foods } from '@/lib/watch'
import { Evidence } from '@/components/evidence'

export function Collection({ items = foods }: { items?: typeof foods }) {
  return (
    <div className="collection">
      {items.map((food) => (
        <Link key={food.id} to={'/foods/' + food.id}>
          <div className={'photo ' + food.id} />
          <div className="family">{food.family}</div>
          <h3>
            {food.name}
            <ArrowUpRight size={21} />
          </h3>
        </Link>
      ))}
    </div>
  )
}

export function Dossier() {
  const { slug } = useParams()
  const food = foods.find((item) => item.id === slug)
  if (!food)
    return (
      <div className="shell page">
        Guide unavailable.{' '}
        <Link className="text-link" to="/search">
          Browse products
        </Link>
      </div>
    )
  return (
    <article key={slug} className="shell page">
      <Link className="text-link" to="/search">
        ← Explore products
      </Link>
      <div className="spread">
        <div className={'photo ' + food.id} />
        <div>
          <div className="kicker">{food.family} · Category guide · Demo</div>
          <h1>{food.name}</h1>
          <p className="intro">{food.check} Choose a specific pack to compare its declarations.</p>
          <Link className="text-link mt-4" to={'/search?q=' + encodeURIComponent(food.name)}>
            Find packaged products <ArrowUpRight size={17} />
          </Link>
        </div>
      </div>
      <Evidence parameters={food.parameters} />
      <div className="columns-info">
        <section>
          <h2>Nutrition label</h2>Values depend on the pack.{' '}
          <Link className="text-link" to="/label">
            Enter a label
          </Link>
        </section>
        <section>
          <h2>Ingredients</h2>Ingredient and allergen details are unavailable at category level.
        </section>
      </div>
      <section>
        <h2 className="editor">Laboratory evidence</h2>
        <p className="intro">No authenticated report is available for this category guide.</p>
      </section>
      <Context product={food.name} />
    </article>
  )
}

export function Context({ product }: { product?: string }) {
  return (
    <div className="columns-info">
      <section>
        <h2>Self-testing</h2>No reviewed home test is available here. Record the pack condition and purchase
        date. A visual observation alone cannot establish adulteration.
      </section>
      <section>
        <h2>Past grievances</h2>
        Browse the public records by product or purchase locality.
        <br />
        <Link to={'/community?product=' + encodeURIComponent(product || '')} className="text-link">
          Search grievances
        </Link>
      </section>
      <section>
        <h2>Community evidence</h2>No independently verified sample evidence available.{' '}
        <Link className="text-link" to="/community/submit">
          Submit an observation
        </Link>
      </section>
      <section>
        <h2>Official records</h2>
        <Link className="text-link" to="/food-safety">
          Check the reviewed FIRA records
        </Link>{' '}
        or consult the{' '}
        <a className="text-link" href="https://foscos.fssai.gov.in/food-recall">
          FoSCoS recall portal
        </a>
        .
      </section>
    </div>
  )
}

export function About() {
  return (
    <article className="shell page reading">
      <div className="kicker">About Talk4Food</div>
      <h1>Our methodology</h1>
      <p>
        We organise food questions by product, sample and source. A category guide lists parameters to
        investigate. It cannot describe the contents of a particular batch.
      </p>
      <h2>Reading the evidence</h2>
      <p>
        Each segment represents one check. Green means a specific criterion was met. Amber flags a comparison
        that needs context. Red marks an adverse finding. Grey means the information is missing or
        insufficient. The ring gives no overall safety verdict.
      </p>
      <h2>Sources and limits</h2>
      <p>
        Open Food Facts supplies contributor-reported product data. Confirm it against the pack. Label checks
        use FSSAI claim criteria. Dietary context draws on ICMR–NIN. User-entered lab measurements remain
        unverified. Our official search covers three reviewed FIRA import rejections.
      </p>
      <h2>Right of reply</h2>
      <p>
        Food Watch publishes a limited summary after review. Reviewers can document evidence, invite a response and record a
        decision. A grievance is an allegation. Silence establishes no wrongdoing. Only general locality and
        product information appear in the community list.
      </p>
      <Link className="text-link" to="/food-safety">
        Official source directory →
      </Link>
    </article>
  )
}

export function Awareness() {
  return (
    <article className="shell page reading">
      <div className="kicker">News & awareness</div>
      <h1>Food watch briefing</h1>
      <h2>Where to check for a recall</h2>
      <time>18 March 2026 · FSSAI order</time>
      <p>
        FSSAI announced the Food Recall facility on FoSCoS. Check the product and lot details in the official
        notice against your packet.
      </p>
      <a
        className="text-link"
        href="https://www.fssai.gov.in/upload/advisories/2026/03/69bbb3b762053Order%20dt.%2018.03.2026_Implementation%20of%20Food%20Recall%20functionality%20in%20FoSCoS.pdf"
      >
        Read the order ↗
      </a>
      <h2>What an import rejection tells you</h2>
      <p>
        A rejection concerns a particular consignment. A name match cannot identify the pack in your kitchen.
        Check the published reason, date and identifiers before drawing conclusions.
      </p>
      <Link className="text-link" to="/food-safety">
        Browse official sources →
      </Link>
    </article>
  )
}
