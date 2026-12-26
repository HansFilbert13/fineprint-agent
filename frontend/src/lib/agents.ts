import type { Agent } from './types'

type About = {
  name: string
  does: string
  id: Agent | null // null while the agent does not exist yet
}

/** What the "New research" window offers. The server has the same list, see backend api/store.py. */
export const AGENTS: About[] = [
  { id: 'credit', name: 'Credit', does: 'Checks a loan application against the audited accounts' },
  { id: null, name: 'Startup', does: 'Checks a pitch deck before an investment' },
]

export function agentName(id: Agent): string {
  return AGENTS.find((agent) => agent.id === id)?.name ?? id
}
