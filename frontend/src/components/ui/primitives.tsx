import type { ComponentProps } from 'react'
import { clsx, type ClassValue } from 'clsx'
import { cva } from 'class-variance-authority'
import { twMerge } from 'tailwind-merge'

export function cn(...values: ClassValue[]) {
  return twMerge(clsx(values))
}

export const buttonVariants = cva(
  'inline-flex min-h-11 shrink-0 items-center justify-center gap-2 rounded-xl px-4 text-sm font-semibold transition-colors focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-55',
  {
    variants: { variant: {
      default: 'bg-primary text-primary-foreground hover:bg-[#124a31]',
      outline: 'border border-border bg-card hover:bg-muted',
      ghost: 'hover:bg-muted',
    } },
    defaultVariants: { variant: 'default' },
  },
)

export function Button({ className, variant, type = 'button', ...props }: ComponentProps<'button'> & {
  variant?: 'default' | 'outline' | 'ghost'
}) {
  return <button type={type} className={cn(buttonVariants({ variant }), className)} {...props} />
}

export function Card({ className, ...props }: ComponentProps<'div'>) {
  return <div className={cn('rounded-2xl border border-border bg-card text-card-foreground', className)} {...props} />
}

export function Input({ className, ...props }: ComponentProps<'input'>) {
  return <input className={cn('field', className)} {...props} />
}
