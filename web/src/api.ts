const BASE = import.meta.env.VITE_API ?? 'http://localhost:8001'

export interface Vessel {
  id: string
  name: string
  arrival: number
  length: number
  work: number
  max_cranes: number
  weight: number
}

export interface Placed {
  vessel: string
  start: number
  end: number
  position: number
  cranes: number
}

export interface PlanView {
  assignments: Placed[]
  violations: string[]
  cost: number | null
}

export interface InstanceView {
  name: string
  quay_length: number
  cranes: number
  lower_bound: number
  vessels: Vessel[]
  plans: Record<string, PlanView | null>
}

export interface Understood {
  delays: { vessel: string; earliest_hour: number }[]
  keep: string[]
  positions: { vessel: string; min_metre: number; max_metre: number }[]
  max_cranes: { vessel: string; cranes: number }[]
}

export interface ReplanView {
  understood: Understood
  status: string
  plan: PlanView | null
  previous_cost: number
  changed: string[]
  seconds: number
}

async function json<T>(r: Promise<Response>): Promise<T> {
  const res = await r
  if (!res.ok) throw new Error(`${res.status} ${await res.text()}`)
  return res.json()
}

export const api = {
  instances: () => json<string[]>(fetch(`${BASE}/instances`)),
  instance: (name: string) => json<InstanceView>(fetch(`${BASE}/instances/${name}`)),
  results: () => json<Record<string, any>>(fetch(`${BASE}/results`)),
  replan: (instance: string, request: string, plan: Placed[]) =>
    json<ReplanView>(
      fetch(`${BASE}/replan`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          instance,
          request,
          plan: plan.map(({ vessel, start, position, cranes }) => ({ vessel, start, position, cranes })),
        }),
      }),
    ),
}
