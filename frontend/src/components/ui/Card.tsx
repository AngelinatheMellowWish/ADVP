import type { HTMLAttributes, ReactNode } from 'react'

type CardProps = HTMLAttributes<HTMLElement> & { children: ReactNode }

export function Card({ className, children, ...rest }: CardProps) {
  return (
    <section className={className ? `card ui-card ${className}` : 'card ui-card'} {...rest}>
      {children}
    </section>
  )
}

type CardHeaderProps = {
  title: ReactNode
  subtitle?: ReactNode
  actions?: ReactNode
}

export function CardHeader({ title, subtitle, actions }: CardHeaderProps) {
  return (
    <div className="card-head">
      <div>
        <h3>{title}</h3>
        {subtitle ? <span className="sub">{subtitle}</span> : null}
      </div>
      {actions ? <div className="card-head-actions">{actions}</div> : null}
    </div>
  )
}

type CardBodyProps = HTMLAttributes<HTMLDivElement> & { children: ReactNode }

export function CardBody({ className, children, ...rest }: CardBodyProps) {
  return (
    <div className={className ? `card-body ${className}` : 'card-body'} {...rest}>
      {children}
    </div>
  )
}
