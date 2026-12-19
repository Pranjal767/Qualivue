import { ExternalLink, FileCheck2, FlaskConical } from 'lucide-react'

const findings = [
  { count: '6 samples', finding: 'Hydrogen peroxide detected' },
  { count: '3 samples', finding: 'Detergent detected' },
  { count: '2 samples', finding: 'Urea detected' },
  { count: '1 sample', finding: 'Neutralizer detected' },
]

export function DocumentedSampleFindings() {
  return (
    <section className="my-8 rounded-2xl border bg-white p-5 sm:p-7" aria-labelledby="documented-findings-title">
      <div className="flex items-center gap-3">
        <span className="banner-icon"><FlaskConical size={21} aria-hidden="true" /></span>
        <div>
          <p className="kicker">Official laboratory survey</p>
          <h2 id="documented-findings-title" className="editor">Documented milk sample findings</h2>
        </div>
      </div>
      <p className="my-4 text-sm leading-relaxed">
        In FSSAI’s National Milk Safety and Quality Survey (2018), 12 of 6,432 milk samples were confirmed as
        adulterated and unsafe after laboratory confirmation. These anonymized findings are historical examples;
        they do not identify a current brand, seller, or product.
      </p>
      <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {findings.map((item) => (
          <li key={item.finding} className="rounded-xl border bg-slate-50 p-4">
            <strong className="block text-lg">{item.count}</strong>
            <span className="text-sm text-muted-foreground">{item.finding}</span>
          </li>
        ))}
      </ul>
      <p className="mt-4 text-sm text-muted-foreground">
        FSSAI reported the affected samples across Telangana (9), Madhya Pradesh (2), and Kerala (1). It reported
        the adulterant counts for the survey as a whole, not a state-by-adulterant breakdown.
      </p>
      <div className="mt-4 flex flex-wrap gap-x-5 gap-y-2 text-sm">
        <a className="text-link" href="https://fssai.gov.in/upload/uploadfiles/files/Report_Milk_Survey_NMQS_Final_18_10_2019.pdf" target="_blank" rel="noreferrer">
          Read the FSSAI survey <ExternalLink size={14} aria-hidden="true" />
        </a>
        <a className="text-link" href="https://eatrightindia.gov.in/dart/" target="_blank" rel="noreferrer">
          FSSAI household screening guide <ExternalLink size={14} aria-hidden="true" />
        </a>
      </div>
      <p className="mt-3 text-xs text-muted-foreground">
        Household screening guides are for awareness. A home test or visual suspicion is not a laboratory finding
        and should not be used to accuse a particular product or business.
      </p>
    </section>
  )
}

export function ComplaintPreparation() {
  return (
    <section className="my-6 rounded-2xl border bg-white p-5 sm:p-7" aria-labelledby="complaint-prep-title">
      <div className="flex items-center gap-3">
        <span className="banner-icon"><FileCheck2 size={21} aria-hidden="true" /></span>
        <div>
          <p className="kicker">Before you start</p>
          <h2 id="complaint-prep-title" className="editor">Information to prepare</h2>
        </div>
      </div>
      <div className="mt-4 grid gap-5 md:grid-cols-2">
        <div>
          <h3 className="font-semibold">Needed for this Talk4Food community report</h3>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-muted-foreground">
            <li>Whether the concern is about a local seller or a packaged brand</li>
            <li>Food category, purchase/sample locality, and date</li>
            <li>Seller, outlet, brand, or manufacturer name</li>
            <li>A factual description of what you noticed</li>
          </ul>
        </div>
        <div>
          <h3 className="font-semibold">Prepare for an official FSSAI complaint</h3>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-muted-foreground">
            <li>Valid email or mobile number for consumer registration and OTP verification</li>
            <li>Food business or seller name and its FSSAI licence/registration number, if available</li>
            <li>Product name, batch/lot and expiry date, purchase date/location, and a clear product photo or bill</li>
            <li>Keep the original pack and receipt in case an authority asks to inspect them</li>
          </ul>
        </div>
      </div>
      <p className="mt-4 rounded-xl bg-amber-50 p-4 text-sm">
        Report what you observed; do not state that adulteration is confirmed unless you have an official test result.
        Do not upload identity documents, home addresses, or other people’s personal details. Talk4Food reports are
        community records and are not submitted to FSSAI. This form does not collect the FSSAI licence number.
      </p>
      <p className="mt-4 text-sm">
        To file an official complaint or check the current FSSAI process, use{' '}
        <a className="text-link" href="https://foscos.fssai.gov.in/consumergrievance/faqs" target="_blank" rel="noreferrer">
          FSSAI Food Safety Connect FAQs <ExternalLink size={14} aria-hidden="true" />
        </a>. FSSAI asks consumers to register with a valid email or mobile number and recommends supporting proof
        such as a product photo or purchase bill.
      </p>
    </section>
  )
}
