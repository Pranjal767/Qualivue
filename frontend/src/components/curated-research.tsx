import summaries from '@/lib/overviews.json'
import type { ProductResearch, ResearchEvidence, ResearchSource, ResearchStandard } from '@/lib/api'
import { SourceLink } from './source-link'
import { BookOpen, FlaskConical, Files } from 'lucide-react'

type Fields = Record<string, unknown>
const object = (v: unknown): Fields => v && typeof v === 'object' && !Array.isArray(v) ? v as Fields : {}
const rows = (v: unknown): Fields[] => Array.isArray(v) ? v.map(object) : []
const missing = 'Not recorded'
const labels: Record<string,string> = {
  VERIFIED_PRIMARY_SOURCE: 'Verified Primary Source', SOURCE_FOUND_NOT_FULLY_VERIFIED: 'Source found, verification incomplete',
  NOT_FOUND: 'Not found', SELF_DECLARED: 'Self-declared', less_than: '<', greater_than: '>', lte: '<=', gte: '>=',
  e_coli: 'E. coli', s_aureus: 'S. aureus', tss: 'Total soluble solids', limit_numeric: 'Limit',
  report_limit_at_time: 'Limit cited at the time', numeric_value: 'Measured value', as_received: 'As Received',
}
function readable(v: unknown): string {
  if (v == null || v === '') return missing
  const s = String(v)
  if (typeof v === 'boolean') return v ? 'Yes' : 'No'
  if (labels[s]) return labels[s]
  if (/^[a-zA-Z0-9_]+$/.test(s) && s.includes('_')) return s.toLowerCase().split('_').map(w => w.charAt(0).toUpperCase()+w.slice(1)).join(' ')
  return s.replace(/\b(?:[A-Z]{1,3}-)?[ES]\d{3,}\b/g, 'the cited record')
}
function Facts({ data }: { data: Fields }) {
  return <dl className="facts">{Object.entries(data).filter(([k,v]) => v != null && !/(^id$|_ids?$|url|path|traceback|^raw$)/.test(k)).map(([key,v]) =>
    <div key={key}><dt>{readable(key)}</dt><dd>{(Array.isArray(v) ? v : [v]).map((entry,i) =>
      typeof entry === 'object' && entry !== null ? <Facts key={i} data={object(entry)}/> : <span key={i}>{readable(entry)}</span>)}</dd></div>)}</dl>
}
function Status({ item }: {item: ResearchSource | ResearchEvidence | ResearchStandard}) {
  return <div className="verification">
    <span>Source · {readable(item.source_verification_status)}</span>
    <span>Evidence · {readable(item.evidence_verification_status)}</span>
    <span>Publication · {readable(item.publication_status)}</span>
  </div>
}
function Citations({ item, sources }: {item: ResearchEvidence | ResearchStandard; sources: ResearchSource[]}) {
  return <div className="citations">{item.source_revision_ids.length ? item.source_revision_ids.map(id => {
    const s = sources.find(x => x.id === id)
    return <SourceLink key={id} className="text-link" href={s?.url}>{s?.title || 'View source document'} ↗</SourceLink>
  }) : 'Source link unavailable'}</div>
}

function Measurement({ row }: {row: Fields}) {
  const {parameter, comparator, numeric_value, reported_value, unit, ...rest} = row
  const amount = reported_value ?? numeric_value ?? row.value ?? row.result
  return <div className="measurement"><strong>{readable(parameter)}</strong>
    <b>{comparator ? readable(comparator)+' ' : ''}{readable(amount)} {unit ? readable(unit) : ''}</b>
    <Facts data={rest}/></div>
}
function Finding({ item, sources }: {item: ResearchEvidence; sources: ResearchSource[]}) {
  const raw = item.raw
  const subject = object(raw.subject), sample = object(raw.sample)
  const title = [readable(item.evidence_type), subject.brand || sample.brand, subject.variant || sample.variant].filter(Boolean).map(readable).join(' · ')
  return <details className="finding">
    <summary>{title || readable(item.evidence_type)} <small>{readable(item.evidence_verification_status)}</small></summary>
    {item.finding && <p>{readable(item.finding)}</p>}
    {item.interpretation && <p>{readable(item.interpretation)}</p>}
    <Status item={item}/>
    <Facts data={{type:item.evidence_type, product:subject.product, report_date:item.report_date, sample:raw.sample,
      laboratory:raw.laboratory, tests:raw.tested_parameters, document_date:raw.document_date, publication_date:raw.publication_date}}/>
    {rows(raw.results).map((row,i) => <Measurement key={i} row={row}/>)}
    {typeof raw.original_source_excerpt === 'string' && <blockquote>{readable(raw.original_source_excerpt)}</blockquote>}
    <Citations item={item} sources={sources}/>
  </details>
}
function ReportCard({ source, entries, sources }: {source?: ResearchSource; entries: ResearchEvidence[]; sources: ResearchSource[]}) {
  const lead = entries.find(x => x.finding) ?? entries[0]
  const results = entries.flatMap(x => rows(x.raw.results))
  const tests = [...new Set(results.map(r => readable(r.parameter)))]
  return <article className="paper">
    <small>{entries.some(e=>e.evidence_type==='peer_reviewed_study') ? 'Published research study' : 'Historical comparative testing'}</small>
    <h4>{source?.title || 'Laboratory report details'}</h4>
    <Facts data={{laboratory:lead.laboratory || object(lead.raw.laboratory).name || missing,
      report_date:lead.report_date || source?.publication_date || missing, batch:object(lead.raw.sample).batch_code || missing,
      tests:tests.length ? tests.join(', ') : 'See report summary'}}/>
    {lead.finding && <p>{readable(lead.finding)}</p>}
    <Status item={lead}/>
    <p>These findings concern the samples in this report. No match to your pack has been established.</p>
    {source?.url && <SourceLink className="report-button" href={source.url}>View published report ↗</SourceLink>}
    <details><summary>View laboratory report details · {entries.length} records</summary>
      {entries.map((e,i) => <Finding key={i} item={e} sources={sources}/>)}
    </details>
  </article>
}

function Standard({ group, sources, name }: {group:ResearchStandard[]; sources: ResearchSource[]; name:string}) {
  const first = group[0]
  const params = rows(first.raw.parameters)
  const preview = params.slice(0,3).map(p => {
    const rule = rows(p.requirements).find(r => r.category === name.toLowerCase()) ?? rows(p.requirements)[0] ?? p
    const limit = rule.limit_numeric != null ? [rule.operator,rule.limit_numeric,p.unit].filter(x=>x!=null).map(readable).join(' ') : p.requirement
    return readable(p.parameter)+(limit ? ' '+limit+(rule.category ? ' ('+readable(rule.category)+')' : '') : '')
  })
  return <article className="paper">
    <small>{first.issuer || 'Authority not recorded'} · {name}</small>
    <h4>{first.section || first.title}</h4>
    <p>{preview.join(' · ') || 'See the recorded requirements below.'}</p>
    {params.some(p=>p.requirement_status==='unknown') && <p>Limits await verification.</p>}
    <p>{first.title}</p>
    {group.map((s,i) => <div key={i}>
      {s.title !== first.title && <p>{s.title}</p>}
      <Status item={s}/>
      <Citations item={s} sources={sources}/>
      <details><summary>Technical requirements {group.length>1 ? '· Reference '+(i+1) : ''}</summary>
        <Facts data={{version:s.raw.document_version, effective_date:s.raw.effective_date, compendium_date:s.raw.compendium_date,
          requirements:s.raw.requirements, labelling_requirements:s.raw.labelling_requirements, forbidden:s.raw.forbidden,
          amendments:s.raw.amendments, note:s.raw.note, notes:s.raw.notes, identity_method:s.raw.identity_method}}/>
        {rows(s.raw.parameters).map(({parameter,...rest},j) => <section className="parameter" key={j}><strong>{readable(parameter)}</strong><Facts data={rest}/></section>)}
      </details>
    </div>)}
  </article>
}
export function Overview({research,code,name}:{research:ProductResearch;code:string;name:string}) {
  const entry = (summaries as Record<string,{finding:string;summary:string}>)[code]
  const basis = research.evidence.find(e=>entry && e.finding===entry.finding && e.evidence_verification_status!=='NOT_FOUND')
  const historical = research.evidence.find(e=>e.evidence_type==='historical_comparative_test' && e.finding)
  const properties = [...new Set(research.standards.flatMap(s=>rows(s.raw.parameters).map(p=>readable(p.parameter))))].slice(0,4)
  return <div className="research">
    <section className="paper"><h2>AI-Based Overview</h2>
      {basis ? <><small>AI-generated from the cited record · {readable(basis.evidence_verification_status)}</small><p>{entry.summary}</p>
        <details><summary>Supporting evidence</summary><p>{readable(basis.finding)}</p><Citations item={basis} sources={research.sources}/></details></>
        : <p>Insufficient evidence for a grounded overview of {name}.</p>}
      {!!properties.length && <p>Properties listed for review · {properties.join(', ')}</p>}
      {historical && <p>Historical samples · {readable(historical.finding)} <a href="#Laboratory" className="text-link">Check report</a></p>}
      <p>Check the pack description, ingredients and batch before purchase. Category records cannot establish what is in your pack.</p>
    </section>
    <section className="paper vulnerability"><div className="ring" aria-hidden="true"><b>?</b></div><div>
      <h2>Adulteration Vulnerability Indicator</h2><strong>Insufficient Evidence</strong>
      <p>Comparative coverage is missing for {name}. No relative category ranking can be assigned.</p>
      <details><summary>How we assess a category</summary>
        <p>Low, moderate or high requires a published comparison of adulteration patterns across categories using comparable sampling, dates, definitions and denominators. We would use the published bands. Individual samples, screening methods and report counts cannot establish relative vulnerability or batch safety.</p>
        {!!research.sources.length && <a className="text-link" href="#Sources">Review available sources</a>}
      </details></div></section>
  </div>
}
export function CuratedResearch({research,name,category}:{research:ProductResearch;name:string;category?:string|null}) {
  const {standards,evidence,sources}=research
  const groups = new Map<string, ResearchStandard[]>()
  for(const s of standards){
    const key = [s.issuer,s.section || s.title].join('|')
    groups.set(key,[...(groups.get(key) ?? []),s])
  }
  const reports = new Map<string, ResearchEvidence[]>()
  const other:ResearchEvidence[]=[]
  for(const e of evidence){
    if (/^(independent_laboratory_|historical_comparative_test|official_testing_report|peer_reviewed_study)/.test(e.evidence_type || '') && e.evidence_verification_status!=='NOT_FOUND'){
      const key=e.source_revision_ids[0] || e.id || String(reports.size)
      reports.set(key,[...(reports.get(key) ?? []),e])
    } else other.push(e)
  }
  const ranked = [...reports].map(([id,entries])=>{
    const source=sources.find(s=>s.id===id)
    const priority=Number(!!source?.url)*4 + Number(entries.some(e=>rows(e.raw.results).length>0))*2 + Number(entries.some(e=>e.laboratory || object(e.raw.laboratory).name))
    return {id,entries,source,priority}
  }).sort((a,b)=>b.priority-a.priority)
  const main=ranked.filter(r=>r.source?.url).slice(0,2)
  const additional=ranked.filter(r=>!main.includes(r))
  const card=(r:typeof ranked[number])=><ReportCard key={r.id} entries={r.entries} source={r.source} sources={sources}/>
  const focus:Record<string,string>={dairy:'Composition and dairy standards',spices:'Spice specifications','edible-oils':'Oil specifications',sweeteners:'Composition and authenticity',beverages:'Beverage requirements'}
  return <div className="research">
    <section id="Laboratory"><h2>Key Standards and Laboratory Evidence</h2>
      <p>{standards.length} standards references · {sources.length} sources</p>
      <h3><FlaskConical/>Published testing reports</h3>
      {main.length<2 && <p>{main.length ? 'One report meets' : 'No report meets'} the traceable-source criteria. Laboratory names, sample identity and verification limitations are shown per record.</p>}
      {main.map(card)}
      {!!additional.length && <details><summary>Other testing records ({additional.length}) · review limitations</summary>{additional.map(card)}</details>}
    </section>
    {!!standards.length && <section id="Standards"><h3><BookOpen/>{focus[category || ''] || 'Applicable standards'}</h3>
      <div className="standards-grid">{[...groups].map(([key,group])=><Standard key={key} group={group} sources={sources} name={name}/>)}</div></section>}
    {!!other.length && <section><details><summary><Files className="inline"/> Research notes and gaps ({other.length})</summary>
      {other.map((e,i)=><Finding key={i} item={e} sources={sources}/>)}</details></section>}
    {!!sources.length && <section id="Sources"><h3><BookOpen/>Sources and citations</h3>
      {sources.map((s,i)=><details key={i}><summary>{s.title || readable(s.source_type)}</summary>
        <Status item={s}/><Facts data={{type:s.source_type,organization:s.raw.organization,published:s.publication_date,retrieved:s.retrieved_at,notes:s.raw.notes,doi:s.raw.doi}}/>
        <SourceLink className="text-link" href={s.url}>View original source ↗</SourceLink></details>)}</section>}
  </div>
}
