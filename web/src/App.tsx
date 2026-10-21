import { useEffect, useMemo, useState } from 'react'
import BerthChart from './BerthChart'
import { api, type InstanceView, type PlanView, type ReplanView } from './api'

const PLANNERS: Record<string, string> = {
  fcfs: 'First come, first served',
  llm_once: 'LLM alone',
  llm_reflexion: 'LLM + Reflexion',
  cpsat: 'CP-SAT optimum',
}

const EXAMPLES = [
  'El {a} viene con 6 horas de retraso.',
  'One of the cranes on {b} is down; it can only get 1. Leave {a} exactly where it is.',
  '{b} must berth between metre 400 and 500, near its yard block.',
]

export default function App() {
  const [names, setNames] = useState<string[]>([])
  const [name, setName] = useState('n12-s1')
  const [inst, setInst] = useState<InstanceView | null>(null)
  const [planner, setPlanner] = useState('cpsat')
  const [replanned, setReplanned] = useState<ReplanView | null>(null)
  const [request, setRequest] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [selected, setSelected] = useState<string | null>(null)
  const [results, setResults] = useState<Record<string, any>>({})

  useEffect(() => {
    api.instances().then(setNames).catch((e) => setError(`API not reachable: ${e}`))
    api.results().then(setResults).catch(() => {})
  }, [])

  useEffect(() => {
    setReplanned(null)
    api.instance(name).then((d) => {
      setInst(d)
      const [a, b] = [d.vessels[1], d.vessels[3]].map((v) => v.name.split(' (')[0])
      setRequest(EXAMPLES[0].replace('{a}', a).replace('{b}', b))
    })
  }, [name])

  const optimum = inst?.plans.cpsat?.cost ?? null
  const shown: PlanView | null = replanned?.plan ?? inst?.plans[planner] ?? null
  const conflicted = useMemo(() => {
    const s = new Set<string>()
    for (const v of shown?.violations ?? []) for (const m of v.matchAll(/V\d\d/g)) s.add(m[0])
    return s
  }, [shown])
  const gap = (c: number | null | undefined) =>
    c == null || optimum == null ? '—' : `${((100 * (c - optimum)) / optimum).toFixed(1)}%`

  async function send() {
    if (!inst || !shown) return
    setBusy(true)
    setError('')
    try {
      setReplanned(await api.replan(inst.name, request, (inst.plans.cpsat ?? shown).assignments))
    } catch (e) {
      setError(`Re-planning failed (is Ollama running?): ${e}`)
    } finally {
      setBusy(false)
    }
  }

  const sel = inst?.vessels.find((v) => v.id === selected)
  const selPlan = shown?.assignments.find((a) => a.vessel === selected)

  return (
    <div className="app">
      <header>
        <div className="title">
          <b>BERTH PLANNING BOARD</b>
          <span>Terminal quay {inst?.quay_length ?? '—'} m · {inst?.cranes ?? '—'} quay cranes</span>
        </div>
        <label>
          Scenario
          <select value={name} onChange={(e) => setName(e.target.value)}>
            {names.map((n) => (
              <option key={n} value={n}>
                {n.replace('n', '').replace('-s', ' vessels · seed ')}
              </option>
            ))}
          </select>
        </label>
      </header>
      {error && <div className="error">{error}</div>}

      <nav className="tabs">
        {Object.entries(PLANNERS).map(([k, label]) => {
          const p = inst ? inst.plans[k] : undefined
          const disabled = !p
          return (
            <button
              key={k}
              className={planner === k && !replanned ? 'on' : ''}
              disabled={disabled}
              onClick={() => {
                setPlanner(k)
                setReplanned(null)
              }}
              title={p === undefined ? 'run scripts/plan_benchmark.py to get the LLM plans' : ''}
            >
              <span>{label}</span>
              <small>
                {p === undefined
                  ? 'not run'
                  : p === null
                    ? 'no feasible plan in 5 attempts'
                    : p.violations.length
                      ? `infeasible · ${p.violations.length} violations`
                      : `cost ${p.cost} · gap ${gap(p.cost)}`}
              </small>
            </button>
          )
        })}
        {replanned && (
          <button className="on replan">
            <span>Re-planned</span>
            <small>
              cost {replanned.plan?.cost ?? '—'} (was {replanned.previous_cost})
            </small>
          </button>
        )}
      </nav>

      <main>
        <section className="chart">
          {inst && shown && (
            <BerthChart
              vessels={inst.vessels}
              plan={shown.assignments}
              quay={inst.quay_length}
              cranes={inst.cranes}
              highlight={new Set(replanned?.changed ?? [])}
              conflicted={conflicted}
              selected={selected}
              onSelect={setSelected}
            />
          )}
          <div className="legend">
            <span>
              <i className="tri" /> arrival
            </span>
            <span>
              <i className="dash" /> waiting at anchor
            </span>
            <span>
              <i className="redbox" /> in a violation
            </span>
            <span>
              <i className="ring" /> moved by the re-plan
            </span>
            <span>lower bound {inst?.lower_bound ?? '—'} (everyone berths on arrival with all cranes)</span>
          </div>
          {shown && shown.violations.length > 0 && (
            <div className="violations">
              <h3>Why this plan can't be executed ({shown.violations.length})</h3>
              <ul>
                {shown.violations.slice(0, 12).map((v) => (
                  <li key={v}>{v}</li>
                ))}
              </ul>
            </div>
          )}
        </section>

        <aside>
          <section>
            <h2>Operator request</h2>
            <p className="hint">
              The LLM only translates the request into constraints; CP-SAT computes the plan. English or Spanish.
            </p>
            <textarea value={request} onChange={(e) => setRequest(e.target.value)} rows={4} />
            <div className="row">
              <button className="primary" onClick={send} disabled={busy || !request.trim()}>
                {busy ? 'Re-planning…' : 'Re-plan'}
              </button>
              {replanned && <button onClick={() => setReplanned(null)}>Back to {PLANNERS[planner]}</button>}
            </div>
            {replanned && (
              <div className="understood">
                <h3>What the LLM understood</h3>
                <ul>
                  {replanned.understood.delays.map((d) => (
                    <li key={`d${d.vessel}`}>
                      <b>{d.vessel}</b> not before hour {d.earliest_hour}
                    </li>
                  ))}
                  {replanned.understood.keep.map((k) => (
                    <li key={`k${k}`}>
                      <b>{k}</b> keeps its berth
                    </li>
                  ))}
                  {replanned.understood.positions.map((p) => (
                    <li key={`p${p.vessel}`}>
                      <b>{p.vessel}</b> stern between {p.min_metre} m and {p.max_metre} m
                    </li>
                  ))}
                  {replanned.understood.max_cranes.map((c) => (
                    <li key={`c${c.vessel}`}>
                      <b>{c.vessel}</b> at most {c.cranes} cranes
                    </li>
                  ))}
                </ul>
                <p className="hint">
                  CP-SAT: {replanned.status.toLowerCase()} in {replanned.seconds} s · {replanned.changed.length} vessels
                  moved
                </p>
              </div>
            )}
          </section>

          <section>
            <h2>Vessel</h2>
            {sel && selPlan ? (
              <table className="kv">
                <tbody>
                  <tr><td>Vessel</td><td>{sel.id} · {sel.name}</td></tr>
                  <tr><td>Arrives</td><td>hour {sel.arrival}</td></tr>
                  <tr><td>Length</td><td>{sel.length} m</td></tr>
                  <tr><td>Work</td><td>{sel.work} crane-hours (max {sel.max_cranes} cranes)</td></tr>
                  <tr><td>Priority</td><td>×{sel.weight}</td></tr>
                  <tr><td>Berth</td><td>{selPlan.position}–{selPlan.position + sel.length} m</td></tr>
                  <tr><td>Alongside</td><td>hour {selPlan.start} to {selPlan.end}</td></tr>
                  <tr><td>Waiting</td><td>{selPlan.start - sel.arrival} h</td></tr>
                </tbody>
              </table>
            ) : (
              <p className="hint">Click a vessel on the board.</p>
            )}
          </section>

          {results.planning && (
            <section>
              <h2>Benchmark, 30 scenarios</h2>
              <Bench data={Object.values(results.planning)[0] as Record<string, any>} />
            </section>
          )}
        </aside>
      </main>
    </div>
  )
}

function Bench({ data }: { data: Record<string, any> }) {
  const sizes = Object.keys(data).filter((k) => k.startsWith('n'))
  const pct = (v: number | null) => (v == null ? '—' : `${Math.round(100 * v)}%`)
  return (
    <table className="bench">
      <thead>
        <tr>
          <th>vessels</th>
          <th>FCFS gap</th>
          <th>LLM feasible</th>
          <th>+Reflexion</th>
          <th>gap</th>
        </tr>
      </thead>
      <tbody>
        {sizes.map((k) => (
          <tr key={k}>
            <td>{k.slice(1)}</td>
            <td>{data[k].fcfs_gap_pct.toFixed(1)}%</td>
            <td>{pct(data[k].llm_once_feasible)}</td>
            <td>{pct(data[k].llm_reflexion_feasible)}</td>
            <td>
              {data[k].llm_reflexion_gap_pct_when_feasible == null
                ? '—'
                : `${data[k].llm_reflexion_gap_pct_when_feasible.toFixed(1)}%`}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
