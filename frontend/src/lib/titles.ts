import { createContext, useContext } from 'react'

/** The clean names of this research's files, by doc_id. Quotes are deep inside the page, so they read it from here. */
export const Titles = createContext<Record<string, string>>({})

/** What people see for a file: its clean name, or else its own. */
export function useTitle(docId: string): string {
  return useContext(Titles)[docId] ?? docId
}
