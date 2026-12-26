import Image from 'next/image'
import Link from 'next/link'
import type { ReactNode } from 'react'
import type { Settings } from '@/lib/types'

type Props = {
  settings: Settings | null
  children?: ReactNode // what belongs to this page
}

/** The same on every page. The logo goes back to the home page. */
export default function TopBar({ settings, children }: Props) {
  return (
    <header className="top">
      <Link href="/" className="brand" aria-label="Fine Print, all researches">
        <Image src="/icon.svg" alt="" width="28" height="28" />
        Fine Print
      </Link>
      {children}
      {settings?.practice && <p className="sample">Practice: prepared answers for a made-up company, no model</p>}
      {settings && !settings.practice && <p className="hint model">Model: {settings.model}</p>}
    </header>
  )
}
