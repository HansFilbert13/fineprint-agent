import type { Metadata } from 'next'
import { Hanken_Grotesk, Source_Serif_4 } from 'next/font/google'
import type { ReactNode } from 'react'
import './globals.css'

// To change a font, put another Google Fonts name here and in the import above.
const font = Hanken_Grotesk({ subsets: ['latin'], variable: '--font' })
const headingFont = Source_Serif_4({ subsets: ['latin'], variable: '--heading-font' })

export const metadata: Metadata = {
  title: 'Fine Print',
  description: 'Checks what a borrower says against what the documents show',
}

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={`${font.variable} ${headingFont.variable}`}>
      <body>{children}</body>
    </html>
  )
}
