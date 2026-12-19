import type { ReactNode } from 'react'

export function sourceUrl(value: unknown): string | null {
  if (typeof value !== 'string') return null
  try {
    const url = new URL(value)
    if (url.protocol !== 'https:' || url.username || url.password ||
        /^(localhost|127\.|0\.|\[?::1)/i.test(url.hostname) ||
        /supabase\.|localhost|raw\.githubusercontent\.com|api\./i.test(url.hostname) ||
        /\/(api|rest|graphql|storage)\/|\.(json|py|sql|tsx?)(?:$|\?)/i.test(url.pathname)) return null
    return url.href
  } catch { return null }
}

export function SourceLink({ href, children, className }: { href?: string | null; children: ReactNode; className?: string }) {
  const url = sourceUrl(href)
  return url ? <a href={url} target="_blank" rel="noopener noreferrer" className={className}>{children}</a>
    : <span className={className}>Source link unavailable</span>
}
