import { useQuery, useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router'
import { ArrowRight } from 'lucide-react'
import { request, type ProductResearch, type Product } from '@/lib/api'
import { ProductImage } from '@/components/catalog'

import { CuratedResearch } from '@/components/curated-research'
import { Guide } from '@/components/guide'
import { SourceLink } from '@/components/source-link'
import { Button, Input, buttonVariants } from '@/components/ui/primitives'
import { ErrorNotice, Loading } from '@/components/status'

type Variant={id:string;name:string;guidance:string;composition:string;evidence_scope:string}
type News={title:string;source:string;date:string;classification:string;url:string;summary:string}
type Core={code:string;name:string;category:string;category_name:string;legacy_code:string|null;legacy_id:string|null;
 variants:Variant[];research:ProductResearch;ingredients:string[]|null;composition:string;concerns:string;precautions:string;home_code:string|null;news:News[]}
type Answer={status:string;statements:{text:string;citations:number[]}[];sources:{title:string;url:string;excerpt:string;verification:string|null}[];explanation:string}
const getCatalogue=(signal?:AbortSignal)=>request<Core[]>('/mvp/products',{signal})
import photos from "@/lib/catalogue-images.json"
function picture(p:Core):Product {
 return {id:p.legacy_id||p.code,product_code:p.code,name:p.name,category:p.category,category_name:p.category_name,
 brand:null,variant:null,barcode:null,image_url:p.code==='TF-P009'?'/catalogue/mango.webp':p.code==='TF-P010'?'/catalogue/watermelon.webp':photos[p.legacy_code as keyof typeof photos]?.src ?? null,
 source:'talk4food_research',source_url:null}
}
type Entry = { product: Product; path: string; forms: Variant[] }

function useCatalogue() {
 const research = useQuery({queryKey:['mvp-catalogue'], queryFn:({signal})=>getCatalogue(signal)})
 const entries: Entry[] = (research.data ?? []).map(food=>({
   product:{...picture(food),standard_count:food.research.standards.length,
     evidence_count:food.research.evidence.filter(e=>e.evidence_verification_status!=='NOT_FOUND').length},
   forms:food.variants,path:'/core/'+food.code
 }))
 const status = <>
   {research.isLoading && <Loading label="Loading foods..."/>}
   {research.isError && <ErrorNotice message="Food research is unavailable." retry={()=>void research.refetch()}/>}
 </>
 return {entries,status,loading:research.isLoading,failed:research.isError}
}

export function FoodBot(){
 const [params,setParams]=useSearchParams()
 const {entries,status,loading,failed}=useCatalogue()
 const selected=entries.find(e=>e.product.product_code===params.get('food')) ?? entries[0]
 const variant=selected?.forms.find(v=>v.id===params.get('form')) ?? selected?.forms[0]
 const code=selected?.product.product_code
 return <section className="paper mt-5" aria-label="FoodBot">
 <h2 className="text-2xl font-bold">Ask FoodBot</h2>
 <p>Choose a food and market form to ask a question about the published evidence.</p>
 {status}
 {!failed&&!loading&&!selected&&<p>No foods available.</p>}
 {selected&&code&&variant&&<>
 <div className="my-4 grid gap-4 sm:grid-cols-2">
 <label className="form-label">Food<select autoFocus={params.has('ask')} className="field" value={code} onChange={e=>setParams({food:e.target.value})}>
 {entries.map(({product:p})=><option key={p.product_code} value={p.product_code!}>{p.name}</option>)}</select></label>
 <label className="form-label">Market form<select className="field" value={variant.id} onChange={e=>setParams({food:code,form:e.target.value})}>
 {selected.forms.map(v=><option key={v.id} value={v.id}>{v.name}</option>)}</select></label></div>
 <Explain key={code+variant.id} code={code} variant={variant.id}/>
 <Link className="text-link" to={selected.path+'?variant='+variant.id}>Read the research on {selected.product.name}</Link>
 </>}
 </section>
}

export function MvpDiscovery(){
 const [params,setParams]=useSearchParams()
 const category=params.get('category') || ''
 const q=params.get('q') || ''
 function filter(key:string, value:string) {
   const next=new URLSearchParams(params)
   if(value) next.set(key,value)
   else next.delete(key)
   setParams(next,{replace:true})
 }
 const {entries,status,loading,failed}=useCatalogue()
 const categories=new Map<string,string>()
 for(const {product} of entries) {
   if(product.category) categories.set(product.category,product.category_name || product.category)
 }
 const terms=q.trim().toLowerCase().split(/\s+/)
 const filtered=entries.filter(({product:p,forms})=>{
   const words=[p.name,p.brand,p.product_code,p.category,p.category_name,p.variant,...forms.map(v=>v.name)].join(' ').toLowerCase()
   return (!category || p.category===category) && terms.every(term=>words.includes(term))
 })
 return <section className="discovery">
 <h1 className="text-3xl">Food Products</h1><p className="intro">Food identity, adulteration questions and traceable evidence.</p>
 <label className="form-label my-4">Find a food<Input type="search" value={q} onChange={e=>filter('q',e.target.value)} placeholder="Search foods, categories or market forms"/></label>
 <div className="category-bar">{[['','All foods'],...categories].map(([slug,name])=><button aria-pressed={category===slug} key={slug} onClick={()=>filter('category',slug)}>{name}</button>)}</div>
 {status}
 {!loading && <div className="product-grid">{filtered.map(({product:p,path,forms})=><article key={path}>
 <Link className="research-tile block" to={path}>
 <ProductImage product={p}/><span>{p.category_name}</span><h3>{p.name}</h3>
 {p.variant && <p>{p.variant}</p>}
 <small>{p.standard_count} standard references &middot; {p.evidence_count} evidence records</small><ArrowRight size={18}/></Link>
 {forms.length>0 && <div className="flex flex-wrap gap-x-4 px-2 py-2 text-sm">{forms.map(v=>
   <Link className="text-link py-1" key={v.id} to={path+'?variant='+encodeURIComponent(v.id)}>{v.name}</Link>)}</div>}
 </article>)}</div>}
 {!loading && !failed && !entries.length && <p className="unavailable">No curated products are available yet.</p>}
 {!loading && !!entries.length && !filtered.length && <p className="unavailable" role="status">No matching foods. <button className="text-link" onClick={()=>setParams({})}>Clear filters</button></p>}
 </section>
}
export function CoreSearch(){return <div className="shell page"><MvpDiscovery/></div>}
function Explain({code,variant}:{code:string;variant:string}){
 const [question,setQuestion]=useState('')
 const ask=(q:string)=>request<Answer>('/mvp/products/'+code+'/ask',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({variant,question:q})})
 const answer=useMutation({mutationFn:ask})
 const render=(data:Answer,prefix:string)=><div><p className="text-sm text-muted-foreground">{data.explanation}</p>
 {data.statements.map((s,i)=><p className="my-3" key={i}>{s.text} {s.citations.map(n=><a className="text-link" key={n} href={'#citation-'+prefix+'-'+variant+'-'+n}>[{n+1}]</a>)}</p>)}
 {data.sources.map((s,i)=><details key={i} id={'citation-'+prefix+'-'+variant+'-'+i}><summary>Source {i+1} · {s.title}</summary><p>{s.verification?.replaceAll('_',' ').toLowerCase()||'Verification not recorded'}</p><p>{s.excerpt}</p><SourceLink href={s.url} className="text-link">Original source</SourceLink></details>)}</div>
 return <div>
 <form onSubmit={e=>{e.preventDefault();answer.mutate(question)}} className="my-4 grid gap-3">
 <label className="form-label">Ask about this food and variant<Input required minLength={3} maxLength={500} value={question} onChange={e=>setQuestion(e.target.value)} placeholder="What does the available testing establish?"/></label>
 <Button type="submit" disabled={answer.isPending||question.trim().length<3}>{answer.isPending?'Retrieving sources...':'Ask FoodBot'}</Button></form>
 {answer.isError&&<ErrorNotice message={answer.error.message}/>}
 {answer.data&&<section aria-label="Research answer">{render(answer.data,"answer")}</section>}
 </div>
}
export function CoreProduct(){
 const {code=''}=useParams()
 const [params,setParams]=useSearchParams()
 const query=useQuery({queryKey:['mvp-product',code],queryFn:({signal})=>request<Core>('/mvp/products/'+code,{signal})})
 if(query.isLoading)return <div className="shell page"><Loading/></div>
 if(query.isError)return <div className="shell page"><ErrorNotice message={query.error.message}/></div>
 const p=query.data!
 const v=p.variants.find(v=>v.id===params.get('variant'))??p.variants[0]
 return <div className="shell page"><Link className="text-link" to="/search">Food Products</Link>
 <div className="product-heading"><ProductImage product={picture(p)}/><div className="flex-1"><small>{p.category_name}</small><h1>{p.name}</h1>
 <label className="form-label mt-4">Market form<select className="field" value={v.id} onChange={e=>setParams({variant:e.target.value})}>{p.variants.map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select></label></div>
 </div>
 <div className="paper"><h2 className="font-bold">Product Overview</h2><p>{p.composition}</p><p>{p.concerns}</p><p>{p.precautions}</p><p className="mt-3">{v.guidance}</p>
 <details><summary>Composition and source register</summary><p>{v.composition}</p><p>Actual ingredients require a label or sample record.</p><p>{v.evidence_scope}</p>
 {p.research.sources.map((s,i)=><p key={i}><SourceLink className="text-link" href={s.url}>{s.title}</SourceLink> {String(s.raw.organization || '')} &middot; {s.publication_date || 'Date unavailable'} &middot; {s.source_type?.replaceAll('_',' ')} &middot; {s.source_verification_status?.replaceAll('_',' ')}</p>)}</details></div>
 <div className="report space-y-5 mt-5">
 <section className="paper"><h2 className="text-xl font-bold">Ask FoodBot about {p.name}</h2><Explain key={code+v.id} code={code} variant={v.id}/></section>
 <section className="paper"><h2 className="text-xl font-bold">Methods and research</h2>
 <p>Published work describes specific studies or methods. Talk4Food has not tested your purchase.</p>
 {p.research.evidence.filter(e=>e.id?.startsWith('reference-')).map(e=>{
   const source=p.research.sources.find(s=>s.id===e.source_revision_ids[0])
   return <article className="my-4 border-t pt-4" key={e.id}><h3 className="font-bold">{source?.title}</h3><p>{e.finding}</p>
   <SourceLink className="text-link" href={source?.url ?? null}>{String(source?.raw.organization)} &middot; {source?.publication_date || 'Date unavailable'}</SourceLink></article>
 })}
 </section>
 {p.home_code && code!=='TF-P003' && !(code==='TF-P008'&&v.id==='ground')
   ? <Guide code={p.home_code} name={p.name} category={p.category_name}/>
   : <section className="paper guide"><h2>Home Testing Guide</h2><p>No validated household procedure is provided for this form. Colour, smell or appearance cannot establish chemical treatment. Keep purchase details and seek laboratory testing if concerned.</p></section>}
 <CuratedResearch research={p.research} name={p.name} category={p.category}/>
</div><p className="photo-caption">Illustrative photograph. <Link className="text-link" to="/photo-credits">Photo credits</Link></p>
 </div>
}
export function ScannerResearch({name}:{name:string|null}){
 const {entries,status,loading,failed}=useCatalogue()
 const candidates=entries.filter(({product})=>name?.toLowerCase().includes(product.name.toLowerCase().replace(' powder','')))
 return <section className="paper"><h2 className="font-bold">Explore the food research</h2><p>Choose the matching food and market form. A label name alone cannot establish identity.</p>
 {status}
 {!loading && !failed && !entries.length && <p>No curated products are available yet.</p>}
 {!loading && (candidates.length?candidates:entries).map(({path,product})=><Link key={path} to={path} className={buttonVariants({variant:'ghost'})}>{product.name}</Link>)}
 <Link className="text-link" to="/search">Explore all products</Link></section>
}
