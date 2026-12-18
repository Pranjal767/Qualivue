import { AlertCircle, LoaderCircle, SearchX } from 'lucide-react'
import { Card, Button } from '@/components/ui/primitives'

export function Loading({ label = 'Loading…' }: { label?: string }) {
  return <div role="status" className="flex items-center gap-3 py-8 text-muted-foreground">
    <LoaderCircle size={19} aria-hidden="true" className="motion-safe:animate-spin text-primary" />{label}
  </div>
}

export function ErrorNotice({ message, retry }: { message: string; retry?: () => void }) {
  return <div role="alert" className="notice notice-caution">
    <AlertCircle size={19} className="shrink-0" aria-hidden="true" />
    <div className="space-y-3">
      <p>{message}</p>
      {retry && <Button variant="outline" onClick={retry}>Try again</Button>}
    </div>
  </div>
}

export function Empty({ title, detail }: { title: string; detail: string }) {
  return <Card className="grid justify-items-center gap-2 p-10 text-center">
    <SearchX size={30} className="mb-2 text-primary" aria-hidden="true" />
    <h2 className="text-xl font-bold">{title}</h2><p className="text-muted-foreground">{detail}</p>
  </Card>
}
