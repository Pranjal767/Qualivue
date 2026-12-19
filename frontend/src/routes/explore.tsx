import { Link } from 'react-router'
import { ArrowRight, Users, Wheat } from 'lucide-react'
import { FoodBot } from './core'

export function Home() {
  return <div className="shell portal">
    <section className="scan">
      <div className="max-w-lg">
        <span className="scan-tag">Talk4Food</span>
        <h1>Know the food you buy.</h1>
        <p>Explore Indian food standards, understand published tests and report concerns in your community.</p>
      </div>
    </section>
    <FoodBot/>
    <div className="my-8 grid gap-5 md:grid-cols-2">
      <Link className="paper space-y-3" to="/search"><Wheat aria-hidden="true"/>
        <h2 className="text-2xl font-bold">Food Products</h2>
        <p>Compare market forms, read original research and learn what a home check can tell you.</p><ArrowRight aria-hidden="true"/>
      </Link>
      <Link className="paper space-y-3" to="/community"><Users aria-hidden="true"/>
        <h2 className="text-2xl font-bold">Community Support</h2>
        <p>Report a concern, follow a submission or read published community reports.</p><ArrowRight aria-hidden="true"/>
      </Link>
    </div>
  </div>
}
