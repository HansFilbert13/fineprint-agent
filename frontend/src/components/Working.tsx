type Props = {
  children: string // what is happening
  isLarge?: boolean
}

/** Shown whenever the user has to wait: a page that is being read, line by line. */
export default function Working({ children, isLarge }: Props) {
  return (
    <div className={isLarge ? 'working large' : 'working'} role="status">
      <span className="working-page" aria-hidden="true">
        <i />
        <i />
        <i />
      </span>
      <span>{children}</span>
    </div>
  )
}
