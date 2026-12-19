import { useState, useEffect, type FormEvent } from 'react'
import { Link, NavLink, useParams, useSearchParams } from 'react-router'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { watch, watchError, useWatchAuth, type Detail, type Summary } from '@/lib/watch-api'
import { Loading, ErrorNotice } from '@/components/status'
import { MapPin } from 'lucide-react'
import { Button, Input } from '@/components/ui/primitives'
import { ComplaintPreparation, DocumentedSampleFindings } from '@/components/community-reference'
import { CommunityStories } from '@/components/demo-testimonials'
import {
  distance,
  foods,
  places,
  today,
  types,
  type Place,
  type Status,
} from '@/lib/watch'

const localities = Object.keys(places) as Place[]
const products = [...foods.map((food) => food.name), 'Other']
const options = (values: readonly string[]) => values.map((value) => <option key={value}>{value}</option>)
const attachment = (data: FormData) => {
  const file = data.get('file')
  return file instanceof File && file.size ? file : undefined
}
const MAX_ATTACHMENT = 5 * 1024 * 1024
const ATTACHMENT_TYPES = new Set(['image/jpeg', 'image/png'])
function validAttachment(file: File | undefined) {
  return !file || (file.size > 0 && file.size <= MAX_ATTACHMENT && ATTACHMENT_TYPES.has(file.type))
}
function Download({ item, file }: { item: Detail; file: Detail['attachments'][number] }) {
  const { session } = useWatchAuth()
  const [error, setError] = useState('')
  return <div>
    <button type="button" className="text-link" onClick={() => {
      setError('')
      if (session) void watch.download(item.id, file.id, session.token).catch(e => setError(watchError(e)))
    }}>Download {file.name || 'evidence'}</button>
    {error && <p role="alert">{error}</p>}
  </div>
}

export function Community() {
  const { section } = useParams()
  if (section && !['submit', 'mine'].includes(section)) return <div className="shell page"><h1>Page unavailable</h1><Link to="/community">View existing grievances</Link></div>
  return <CommunityView key={section ?? 'public'} section={section}/>
}

function CommunityView({ section }: { section?: string }) {
  const { session } = useWatchAuth()
  const client = useQueryClient()
  const [busy, setBusy] = useState(false)
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState('')
  const [kind, setKind] = useState<Summary['kind']>(types[0])
  const [receipt, setReceipt] = useState('')
  const [submitError, setSubmitError] = useState('')
  const [params] = useSearchParams()
  const [product, setProduct] = useState(params.get('product') || '')
  const [place, setPlace] = useState<Place | ''>('')
  const [radius, setRadius] = useState(0)
  const [status, setStatus] = useState('')
  const [from, setFrom] = useState('')
  const [until, setUntil] = useState('')
  const [type, setType] = useState('')
  const [filterQuery, setFilterQuery] = useState('')
  const queryParameters = new URLSearchParams()
  if (place) {
    for (const locality of localities) {
      if (radius ? distance(place, locality) <= radius : locality === place) queryParameters.append('place', locality)
    }
  }
  if (product.trim()) queryParameters.set('product', product.trim())
  if (status) queryParameters.set('verification', status)
  if (type) queryParameters.set('kind', type)
  if (from) queryParameters.set('start', from)
  if (until) queryParameters.set('end', until)
  const serialized = queryParameters.toString()
  useEffect(() => {
    const timer = window.setTimeout(() => { setPage(1); setFilterQuery(serialized) }, 250)
    return () => window.clearTimeout(timer)
  }, [serialized])
  const hasValidDates = !from || !until || from <= until
  const list = useQuery({
    queryKey: section === 'mine' ? ['private-watch', session?.id, 'mine', page] : ['watch', filterQuery, page],
    queryFn: () => watch.list(section === 'mine' ? '/grievances/mine' : '/grievances', page,
      section === 'mine' ? session?.token : undefined, section === 'mine' ? '' : filterQuery),
    enabled: (!section && hasValidDates) || (section === 'mine' && !!session),
  })
  const owned = useDetail(selected)
  const cases = list.data ?? []
  const matches = hasValidDates ? cases : []
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitError('')
    if (!session || busy) return
    const form = event.currentTarget
    const data = new FormData(form)
    const party = String(data.get('party') ?? '').trim()
    const observation = String(data.get('observation') ?? '').trim()
    const file = attachment(data)
    if (!party) {
      event.currentTarget.querySelector<HTMLInputElement>('input[name="party"]')?.focus()
      setSubmitError('Enter the dairy, shop, restaurant, seller, brand or manufacturer.')
      return
    }
    if (!observation) {
      event.currentTarget.querySelector('textarea')?.focus()
      setSubmitError('Describe what you observed.')
      return
    }
    if (!validAttachment(file)) {
      setSubmitError('Choose a JPEG or PNG of 5 MiB or less.')
      return
    }
    setBusy(true)
    try {
      const { id } = await watch.submit({
        kind, product: String(data.get('product')), product_name: String(data.get('product_name') || '').trim() || null,
        party, batch: String(data.get('batch') || ''),
        place: data.get('place'), date: data.get('date'), observation,
      }, file ?? null, session.token)
      setReceipt(id)
      form.reset()
      void client.invalidateQueries({ queryKey: ['private-watch', session.id, 'mine'] })
    } catch (error) {
      setSubmitError(watchError(error))
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="shell page watch">
      <div className="kicker">Local reporting</div>
      <h1>Community Support</h1>
      <p className="intro">
        Reports describe allegations. Verification applies to the evidence supplied.
      </p>
      <nav className="tabs">
        <NavLink end to="/community">
          Existing Grievances
        </NavLink>
        <NavLink to="/community/submit">Submit a Grievance</NavLink>
        <NavLink to="/community/mine">My grievances</NavLink>
      </nav>
      {!section && <>
        <CommunityStories />
        <DocumentedSampleFindings />
      </>}
      {section === 'submit' && <ComplaintPreparation />}
      {(section === 'submit' || section === 'mine') && !session ? <SignIn/> : null}
      {section === 'submit' ? session && (
        <form className="form-grid" onSubmit={submit}>
          <label>
            Report category
            <select className="field" value={kind} onChange={(e) => setKind(e.target.value as Summary['kind'])}>
              {options(types)}
            </select>
          </label>
          <label>
            {kind === types[0] ? 'Dairy, shop, restaurant or seller' : 'Brand or manufacturer'}
            <Input required name="party" pattern=".*\S.*" maxLength={120} />
          </label>
          <label>
            Public food category
            <select className="field" name="product" required defaultValue="">
              <option value="" disabled>Choose product</option>
              {options(products)}
            </select>
          </label>
          <label>Exact product name (private)<Input name="product_name" maxLength={120}/></label>
          {kind === types[1] && (
            <label>
              Batch or lot, if available
              <Input name="batch" maxLength={80} />
            </label>
          )}
          <label>
            Purchase or sample locality
            <select name="place" className="field" required>
              <option value="">Choose locality</option>
              {options(localities)}
            </select>
          </label>
          <label>
            Purchase or sample date
            <Input type="date" name="date" max={today()} required />
          </label>
          <label className="wide">
            What did you observe? Omit personal details and addresses.
            <textarea name="observation" required maxLength={1500} className="field" rows={4} />
          </label>
          <label className="wide">
            One supporting photo (optional, JPEG or PNG up to 5 MiB). Choose the product/label or purchase bill.
            <input
              className="file-input"
              name="file"
              type="file"
              accept="image/jpeg,image/png"
            />
          </label>
          <Button type="submit" disabled={busy}>{busy ? "Submitting…" : "Submit grievance"}</Button>
          {submitError && <p role="alert" className="text-caution">{submitError}</p>}
          {receipt && <p role="status">Grievance {receipt} submitted for review.</p>}
        </form>
      ) : section === 'mine' ? session && <>
        <ListState query={list}/>
        {cases.map(row => <Button key={row.id} variant="outline" onClick={() => setSelected(row.id)}>{row.product} · {row.status}</Button>)}
        {list.data?.length === 0 && <p>No submitted grievances.</p>}
        <Pager page={page} setPage={setPage} count={cases.length}/>
        {selected && <ListState query={owned}/>}
        {owned.data && <article className="mt-6 space-y-3">
          <h2 className="editor">{owned.data.product} · {owned.data.status}</h2>
          <p>{owned.data.observation}</p>
          {owned.data.attachments.map(file => <Download key={file.id} item={owned.data} file={file}/>)}
        </article>}
      </> : (
        <>
          <div className="filters">
            <label>
              Purchase locality
              <select
                className="field"
                value={place}
                onChange={(e) => setPlace(e.target.value as Place | '')}
              >
                <option value="">All localities</option>
                {options(localities)}
              </select>
            </label>
            <label>
              Approx. radius
              <select
                className="field"
                disabled={!place}
                value={radius}
                onChange={(e) => setRadius(Number(e.target.value))}
              >
                <option value="0">Locality only</option>
                {[2, 5, 10, 25].map((k) => (
                  <option key={k} value={k}>
                    {k} km
                  </option>
                ))}
              </select>
            </label>
            <label>
              Product
              <Input maxLength={120} value={product} onChange={(e) => setProduct(e.target.value)} />
            </label>
            <label>
              Category
              <select className="field" value={type} onChange={(e) => setType(e.target.value)}>
                <option value="">All categories</option>
                {options(types)}
              </select>
            </label>
            <label>
              From
              <Input type="date" value={from} onChange={(e) => setFrom(e.target.value)} />
            </label>
            <label>
              Through
              <Input type="date" value={until} onChange={(e) => setUntil(e.target.value)} />
            </label>
            <label>
              Verification status
              <select className="field" value={status} onChange={(e) => setStatus(e.target.value)}>
                <option value="">Any verification status</option>
                <option value="verified_evidence">Verified evidence</option>
                <option value="unreviewed">Unreviewed</option>
                <option value="more_evidence_required">More evidence required</option>
              </select>
            </label>
            <Button
              variant="outline"
              onClick={() => {
                setPlace('')
                setRadius(0)
                setType('')
                setProduct('')
                setStatus('')
                setFrom('')
                setUntil('')
              }}
            >
              Clear filters
            </Button>
          </div>
          <p className="my-4 text-sm">
            Distances use approximate purchase locality centres. The explorer shows published reports.
          </p>
          <ListState query={list}/>
          {(!hasValidDates || (list.isSuccess && !matches.length)) && (
            <p role="status">
              {from && until && from > until ? 'Check the date range.' : 'No reports match these filters.'}
            </p>
          )}
          {matches.map((item) => (
            <article className="entry" key={item.id}>
              <strong>
                {item.product} · {item.kind}
              </strong>
              <span>
                <MapPin size={16} />
                {item.place}
              </span>
              <time>{item.date}</time>
              <b>
                {item.status} · {item.id.slice(0, 8)}
              </b>
            </article>
          ))}
          <Pager page={page} setPage={setPage} count={cases.length}/>
        </>
      )}
    </div>
  )
}

const transitions: Record<Status, Status[]> = {
  Submitted: ['Under Review', 'Closed'],
  'Under Review': ['More Evidence Required', 'Verified Evidence', 'Closed'],
  'More Evidence Required': ['Under Review', 'Closed'],
  'Verified Evidence': ['Company Notified', 'Closed'],
  'Company Notified': ['Response Received', 'No Response Received', 'Closed'],
  'Response Received': ['Published', 'Closed'],
  'No Response Received': ['Response Received', 'Published', 'Closed'],
  Published: ['Closed'],
  Closed: [],
}

export function SignIn() {
  const { session, signIn } = useWatchAuth()
  const [busy, setBusy] = useState(false)
  const [mode, setMode] = useState<'login' | 'signup'>('login')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const email = String(form.get('email'))
    const password = String(form.get('password'))
    setBusy(true)
    setError('')
    setMessage('')
    try {
      if (mode === 'signup') {
        await watch.signup(email, password)
        setMessage('Check your email for the confirmation link, then return here to sign in.')
        setMode('login')
      } else await signIn(email, password)
    } catch (error) {
      setError(error instanceof Error ? error.message : 'Sign-in is unavailable.')
    } finally {
      setBusy(false)
    }
  }
  if (session) return <p>Account ID <code>{session.id}</code> · {session.role}</p>
  return <form onSubmit={submit} className="form-grid">
    <label>Email<Input required name="email" type="email" autoComplete="email" maxLength={254}/></label>
    <label>Password<Input required name="password" type="password" maxLength={256}
      minLength={mode === 'signup' ? 12 : 1} autoComplete={mode === 'signup' ? 'new-password' : 'current-password'}/></label>
    <Button type="submit" disabled={busy}>{busy ? 'Please wait…' : mode === 'signup' ? 'Create account' : 'Sign in'}</Button>
    <Button variant="outline" disabled={busy} onClick={() => {setMode(mode === 'login' ? 'signup' : 'login'); setError('')}}>
      {mode === 'login' ? 'Create an account' : 'Use an existing account'}
    </Button>
    {message && <p role="status">{message}</p>}
    {error && <p role="alert">{error}</p>}
  </form>
}

function useDetail(id: string) {
  const { session } = useWatchAuth()
  return useQuery({
    queryKey: ['private-watch', session?.id, 'detail', id],
    queryFn: () => watch.detail(id, session!.token),
    enabled: !!session && !!id,
  })
}

function ListState({query}: {query: {isLoading: boolean; error: Error | null; refetch: () => unknown}}) {
  if (query.isLoading) return <Loading/>
  if (query.error) return <ErrorNotice message={watchError(query.error)} retry={() => void query.refetch()}/>
  return null
}

function Pager({ page, count, setPage }: { page: number; count: number; setPage: (value: number) => void }) {
  if (page === 1 && count < 50) return null
  return <div className="mt-4 flex items-center gap-3">
    <Button variant="outline" disabled={page <= 1} onClick={() => setPage(page-1)}>Previous</Button>
    <span>Page {page}</span>
    <Button variant="outline" disabled={count < 50 || page >= 1000} onClick={() => setPage(page+1)}>Next</Button>
  </div>
}

export function Reviewer() {
  const { session } = useWatchAuth()
  return <div className="shell page review">
    <h1>Evidence review</h1>
    {!session ? <SignIn/> : session.role === 'public'
      ? <p role="status">Reviewer access required. Your account ID is {session.id}.</p>
      : <><p className="intro">Record notices sent through your organisation’s approved channel. A missing response is no proof of wrongdoing.</p>
        {session.role === 'administrator' && <RoleEditor/>}
        <Queue/></>}
  </div>
}

function RoleEditor() {
  const { session } = useWatchAuth()
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    setBusy(true)
    try {
      const result = await watch.role(String(data.get('id')), String(data.get('role')), session!.token)
      setMessage('Account role recorded as ' + result.role + '.')
    } catch (error) {
      setMessage(watchError(error))
    } finally { setBusy(false) }
  }
  return <details className="my-6">
    <summary className="text-link">Manage reviewer permissions</summary>
    <form className="form-grid" onSubmit={submit}>
      <label>Account ID<Input name="id" required maxLength={36}/></label>
      <label>Role<select name="role" className="field"><option value="reviewer">Reviewer</option><option value="public">Public user</option></select></label>
      <Button type="submit" disabled={busy}>Save role</Button>
      {message && <p role="status">{message}</p>}
    </form>
  </details>
}

function Queue() {
  const { session } = useWatchAuth()
  const [page,setPage] = useState(1)
  const [pending,setPending] = useState(true)
  const [selected,setSelected] = useState('')
  const list = useQuery({
    queryKey: ['private-watch', session?.id, 'queue', page],
    queryFn: () => watch.list('/review', page, session!.token),
  })
  const queue = (list.data ?? []).filter(row => !pending || !['Published','Closed'].includes(row.status))
  const id = queue.find(row => row.id === selected)?.id ?? queue[0]?.id ?? ''
  const detail = useDetail(id)
  return <>
    <ListState query={list}/>
    <div className="desk">
      <aside><label><input type="checkbox" checked={pending} onChange={e => setPending(e.target.checked)}/> Pending only on this page</label>
        {queue.map(row => <button key={row.id} aria-pressed={row.id===id} onClick={() => setSelected(row.id)}>
          {row.product} · {row.status}<br/><span className="text-sm">{row.id}</span>
        </button>)}
        {list.isSuccess && queue.length===0 && <p>There are no matching submissions on this page.</p>}
      </aside>
      <div><ListState query={detail}/>{detail.data && <ReviewDetail key={detail.data.id + ':' + detail.data.version} item={detail.data}/>}</div>
    </div>
    <Pager page={page} setPage={setPage} count={list.data?.length ?? 0}/>
  </>
}

function ReviewDetail({item}: {item: Detail}) {
  const {session} = useWatchAuth()
  const client = useQueryClient()
  const [next,setNext] = useState<Status | ''>('')
  const [error,setError] = useState('')
  const [busy,setBusy] = useState(false)
  async function decide(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!next || !session || busy) return
    const data = new FormData(event.currentTarget)
    setBusy(true)
    setError('')
    try {
      await watch.decide(item.id, {
        version: item.version, status: next, note: data.get('note'),
        deadline: data.get('deadline'), reference: data.get('reference'), reply: data.get('reply'),
      }, data.get('file'), session.token)
      await Promise.all([
        client.invalidateQueries({ queryKey: ['private-watch', session.id] }),
        client.invalidateQueries({ queryKey: ['watch'] }),
      ])
    } catch (error) { setError(watchError(error)) }
    finally { setBusy(false) }
  }
  return <article className="space-y-4">
    <h2 className="editor">{item.product} · {item.status}</h2>
    <p>{item.party} · {item.kind} · {item.place} · {item.date} · Batch {item.batch || 'unavailable'}</p>
    <h3>Reported allegation</h3><p className="whitespace-pre-wrap">{item.observation}</p>
    <h3>Private evidence</h3>
    {item.attachments.filter(file => file.purpose==='submission').map(file => <Download key={file.id} item={item} file={file}/>)}
    {item.attachments.every(file => file.purpose!=='submission') && <p>No submission attachment.</p>}
    <h3>Right of reply</h3>
    {item.notification ? <p>Notice recorded {item.notification.at.slice(0,10)} · {item.notification.reference} · Response due {item.notification.deadline}</p> : <p>No notification recorded.</p>}
    {item.response && <><time>{item.response.at.slice(0,10)}</time><p>{item.response.response}</p>
      {item.attachments.filter(file => file.purpose==='response').map(file => <Download key={file.id} item={item} file={file}/>)}
    </>}
    <h3>Decision history</h3>
    {item.history.map(step => <p key={step.version}>{step.at.slice(0,10)} · {step.status} · {step.actor}<br/>{step.note}</p>)}
    {transitions[item.status].length > 0 && <form className="space-y-4" onSubmit={decide}>
      <label>Next status<select className="field" required value={next} onChange={e=>setNext(e.target.value as Status | '')}>
        <option value="">Choose a status</option>
        {transitions[item.status].map(state=><option key={state} disabled={state==='No Response Received' && (!item.notification || today() <= item.notification.deadline)}>{state}</option>)}
      </select></label>
      {next==='Company Notified' && <><label>Notification recipient and reference<Input name="reference" maxLength={120} required/></label>
        <label>Response deadline (India time)<Input type="date" name="deadline" min={today()} required/></label></>}
      {next==='Response Received' && <><label>Company or vendor response<textarea name="reply" className="field" maxLength={2000} required/></label>
        <label>Response image<input type="file" name="file" className="file-input" accept="image/jpeg,image/png"/></label></>}
      <label>Decision notes<textarea name="note" className="field" required maxLength={2000}/></label>
      {error && <p role="alert">{error} <button type="button" className="text-link" onClick={() => void client.invalidateQueries({ queryKey: ['private-watch', session?.id] })}>Reload</button></p>}
      <Button type="submit" disabled={busy || !next}>{busy ? 'Recording…' : 'Record decision'}</Button>
    </form>}
  </article>
}
