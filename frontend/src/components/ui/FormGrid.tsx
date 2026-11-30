import type { HTMLAttributes, ReactNode } from 'react'

type FormGridProps = HTMLAttributes<HTMLDivElement> & { children: ReactNode }

export function FormGrid({ className, children, ...rest }: FormGridProps) {
  return (
    <div className={className ? `form-grid ${className}` : 'form-grid'} {...rest}>
      {children}
    </div>
  )
}

type FieldProps = {
  label: ReactNode
  htmlFor?: string
  full?: boolean
  children: ReactNode
}

export function Field({ label, htmlFor, full, children }: FieldProps) {
  return (
    <div className={full ? 'field full' : 'field'}>
      <label htmlFor={htmlFor}>{label}</label>
      {children}
    </div>
  )
}
