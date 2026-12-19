import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { apiResponse, request, ApiError } from './api'
import type { Place, Status, types } from './watch'

export type Summary = {
  id: string
  kind: (typeof types)[number]
  product: string
  place: Place
  date: string
  status: Status
  verification: 'unreviewed' | 'more_evidence_required' | 'verified_evidence'
}
export type Detail = Summary & {
  party: string
  batch: string | null
  observation: string
  version: number
  attachments: { id: string; name: string; purpose: 'submission' | 'response'; digest: string }[]
  notification: { at: string; deadline: string; reference: string } | null
  response: { at: string; response: string } | null
  history: { version: number; actor: string; at: string; status: Status; note: string }[]
}
type Profile = { id: string; role: 'public' | 'reviewer' | 'administrator' }
const root = '/watch'
const authorization = (token: string) => ({ Authorization: 'Bearer ' + token })
const json = (body: object, token?: string) => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json', ...(token ? authorization(token) : {}) },
  body: JSON.stringify(body),
})
function multipart(record: object, file: FormDataEntryValue | null, token: string) {
  const body = new FormData()
  body.set('record', JSON.stringify(record))
  if (file instanceof File && file.size) body.set('file', file)
  return { method: 'POST', body, headers: authorization(token) }
}

export const watch = {
  login: (email: string, password: string) =>
    request<{ access_token: string; expires_in: number }>(root + '/auth/login', json({ email, password })),
  signup: (email: string, password: string) => apiResponse(root + '/auth/signup', json({ email, password })),
  profile: (token: string) => request<Profile>(root + '/auth/me', { headers: authorization(token) }),
  list: (path: string, page: number, token?: string, filters = '') =>
    request<Summary[]>(root + path + '?page=' + page + (filters ? '&' + filters : ''), { headers: token ? authorization(token) : {} }),
  detail: (id: string, token: string) =>
    request<Detail>(root + '/grievances/' + id, { headers: authorization(token) }),
  submit: (record: object, file: FormDataEntryValue | null, token: string) =>
    request<{ id: string }>(root + '/grievances', multipart(record, file, token)),
  decide: (id: string, record: object, file: FormDataEntryValue | null, token: string) =>
    request<{ version: number }>(root + '/review/' + id + '/decision', multipart(record, file, token)),
  role: (id: string, role: string, token: string) =>
    request<{ role: string }>(root + '/admin/users/' + id + '/role', json({ role }, token)),
  async download(id: string, file: string, token: string) {
    const response = await apiResponse(root + '/grievances/' + id + '/attachments/' + file, {
      headers: authorization(token),
    })
    const url = URL.createObjectURL(await response.blob())
    const link = document.createElement('a')
    link.href = url
    link.download = 'evidence.jpg'
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  },
}

type Session = Profile & { token: string; expires: number }
type Auth = {
  session: Session | null
  signIn: (email: string, password: string) => Promise<void>
  signOut: () => void
}
const AuthContext = createContext<Auth | null>(null)
export function WatchAuth({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null)
  const client = useQueryClient()

  function signOut() {
    setSession(null)
    void client.cancelQueries({ queryKey: ['private-watch'] })
    client.removeQueries({ queryKey: ['private-watch'] })
  }

  useEffect(() => {
    if (!session) return
    const timeout = window.setTimeout(signOut, Math.max(0, session.expires - Date.now()))
    return () => window.clearTimeout(timeout)
  }, [session, client])

  async function signIn(email: string, password: string) {
    const { access_token, expires_in } = await watch.login(email, password)
    const profile = await watch.profile(access_token)
    setSession({ ...profile, token: access_token, expires: Date.now() + expires_in * 1000 })
  }

  return <AuthContext.Provider value={{ session, signIn, signOut }}>{children}</AuthContext.Provider>
}
export function useWatchAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('Food Watch authentication is unavailable.')
  return context
}
export function watchError(error: unknown) {
  if (error instanceof ApiError && error.status === 401) return 'Your session expired. Sign out and sign in again.'
  return error instanceof Error ? error.message : 'Food Watch is unavailable. Try again.'
}
