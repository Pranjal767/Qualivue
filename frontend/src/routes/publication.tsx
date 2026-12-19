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
  const badNews = [
    {
      date: '18 April 2024',
      title: 'Hong Kong suspends sales of several Indian spice mixes',
      summary: 'Reuters reported action following pesticide concerns in named spice-mix consignments. The report concerns particular consignments and jurisdictions, not every pack or brand.',
      source: 'Reuters',
      url: 'https://www.reuters.com/world/india/hong-kong-suspends-sales-three-spice-mixes-made-by-indias-mdh-everest-2024-04-18/',
    },
    {
      date: '30 April 2024',
      title: 'Singapore orders recall of an Everest spice mix',
      summary: 'Reuters reported a recall after Singapore authorities cited pesticide residue concerns for a fish-curry spice-mix product.',
      source: 'Reuters',
      url: 'https://www.reuters.com/world/india/singapore-orders-recall-indias-everest-fish-curry-spice-mix-over-pesticide-2024-04-30/',
    },
    {
      date: '23 April 2024',
      title: 'FSSAI surveillance and compliance work follows overseas spice concerns',
      summary: 'FSSAI published official press and enforcement material around spice sampling and compliance. Read the exact product, parameter, jurisdiction and result in the original notice.',
      source: 'FSSAI press releases',
      url: 'https://www.fssai.gov.in/cms/press-releases.php',
    },
    {
      date: '2024',
      title: 'FSSAI publishes spice-safety and surveillance work',
      summary: 'Official FSSAI materials document sampling, testing and compliance action. Read the exact product, parameter and result before comparing jurisdictions or brands.',
      source: 'FSSAI',
      url: 'https://fssai.gov.in/',
    },
    {
      date: '18 March 2026',
      title: 'Food Recall functionality introduced in FoSCoS',
      summary: 'FSSAI issued an order establishing recall functionality in FoSCoS. A recall notice is specific to the product, lot and circumstances identified in the order.',
      source: 'FSSAI order',
      url: 'https://www.fssai.gov.in/upload/advisories/2026/03/69bbb3b762053Order%20dt.%2018.03.2026_Implementation%20of%20Food%20Recall%20functionality%20in%20FoSCoS.pdf',
    },
  ]

  const goodWork = [
    {
      date: 'Ongoing',
      title: 'Eat Right India consumer awareness programme',
      summary: 'A public initiative promoting safe, healthy and sustainable food practices, with training and awareness resources for consumers and institutions.',
      source: 'Eat Right India',
      url: 'https://eatrightindia.gov.in/',
    },
    {
      date: 'Ongoing',
      title: 'Food Safety Training and Certification (FoSTaC)',
      summary: 'An FSSAI training system for food businesses and handlers, focused on hygiene, safe handling and regulatory understanding.',
      source: 'FoSTaC',
      url: 'https://fostac.fssai.gov.in/',
    },
    {
      date: 'Ongoing',
      title: 'Food fortification programme',
      summary: 'FSSAI information and standards support fortification of staple foods to address micronutrient deficiencies.',
      source: 'FSSAI',
      url: 'https://fssai.gov.in/cms/food-fortification.php',
    },
    {
      date: 'Ongoing',
      title: 'Food Safety on Wheels outreach',
      summary: 'Mobile food-safety awareness units are used for outreach and basic education on safe food practices.',
      source: 'FSSAI',
      url: 'https://fssai.gov.in/cms/food-safety-on-wheels.php',
    },
    {
      date: 'Ongoing',
      title: 'Digital FoSCoS compliance and recall systems',
      summary: 'The FSSAI digital licensing and compliance platform provides searchable official systems for businesses, enforcement and, increasingly, recall workflows.',
      source: 'FoSCoS',
      url: 'https://foscos.fssai.gov.in/',
    },
  ]

  return (
    <article className="shell page reading">
      <div className="kicker">News & awareness</div>
      <h1>Food watch briefing</h1>
      <p className="intro">
        Recent reports and public programmes, with links to the source. Enforcement and recall items are
        jurisdiction- and sample-specific; a name match is not evidence about your pack.
      </p>
      <section className="mt-8">
        <h2>Recent adverse and enforcement news</h2>
        <div className="mt-4 grid gap-4 md:grid-cols-2">
          {badNews.map((item) => (
            <article className="paper" key={item.title}>
              <p className="kicker">{item.date}</p>
              <h3>{item.title}</h3>
              <p>{item.summary}</p>
              <a className="text-link" href={item.url} target="_blank" rel="noreferrer">
                {item.source} · Read source ↗
              </a>
            </article>
          ))}
        </div>
      </section>
      <section className="mt-10">
        <h2>Recent positive work in food safety</h2>
        <div className="mt-4 grid gap-4 md:grid-cols-2">
          {goodWork.map((item) => (
            <article className="paper" key={item.title}>
              <p className="kicker">{item.date}</p>
              <h3>{item.title}</h3>
              <p>{item.summary}</p>
              <a className="text-link" href={item.url} target="_blank" rel="noreferrer">
                {item.source} · Read source ↗
              </a>
            </article>
          ))}
        </div>
      </section>
      <section className="paper mt-10">
        <h2>Where to check for a recall</h2>
        <p>
          Check the product and lot details in an official notice against your packet. A rejection or recall
          may concern a particular consignment; a name match cannot identify the pack in your kitchen.
        </p>
        <Link className="text-link" to="/food-safety">
          Browse official sources →
        </Link>
      </section>
    </article>
  )
}
