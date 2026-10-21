import type { Placed, Vessel } from './api'

interface Props {
  vessels: Vessel[]
  plan: Placed[]
  quay: number
  cranes: number
  highlight: Set<string>
  conflicted: Set<string>
  selected: string | null
  onSelect: (id: string) => void
}

const W = 980
const QUAY_H = 380
const CRANE_H = 70
const PAD = { l: 52, r: 12, t: 18, b: 22 }
const PALETTE = ['#5aa9e6', '#7fc8a9', '#f0a830', '#c792ea', '#ef7b7b', '#64d2c8', '#e0c35c', '#9aa9ff']

export default function BerthChart({ vessels, plan, quay, cranes, highlight, conflicted, selected, onSelect }: Props) {
  const byId = new Map(vessels.map((v) => [v.id, v]))
  const horizon = Math.max(24, ...plan.map((a) => a.end), ...vessels.map((v) => v.arrival)) + 4
  const x = (h: number) => PAD.l + (h / horizon) * (W - PAD.l - PAD.r)
  const y = (m: number) => PAD.t + (m / quay) * QUAY_H
  const days = Array.from({ length: Math.floor(horizon / 24) + 1 }, (_, d) => d * 24)
  const hours6 = Array.from({ length: Math.floor(horizon / 6) + 1 }, (_, i) => i * 6)
  const usage = Array.from({ length: horizon }, (_, h) =>
    plan.filter((a) => a.start <= h && h < a.end).reduce((s, a) => s + a.cranes, 0),
  )
  const cy = (c: number) => PAD.t + QUAY_H + 34 + CRANE_H - (c / cranes) * CRANE_H
  const total = PAD.t + QUAY_H + 34 + CRANE_H + PAD.b

  return (
    <svg viewBox={`0 0 ${W} ${total}`} className="berth">
      <rect x={PAD.l} y={PAD.t} width={W - PAD.l - PAD.r} height={QUAY_H} className="water" />
      {hours6.map((h) => (
        <line key={h} x1={x(h)} x2={x(h)} y1={PAD.t} y2={PAD.t + QUAY_H} className={h % 24 ? 'grid' : 'grid day'} />
      ))}
      {Array.from({ length: Math.floor(quay / 100) + 1 }, (_, i) => i * 100).map((m) => (
        <g key={m}>
          <line x1={PAD.l} x2={W - PAD.r} y1={y(m)} y2={y(m)} className="grid" />
          <text x={PAD.l - 6} y={y(m) + 3} textAnchor="end" className="tick">
            {m} m
          </text>
        </g>
      ))}
      {days.map((d) => (
        <text key={d} x={x(d) + 3} y={PAD.t - 5} className="tick">
          day {d / 24 + 1}
        </text>
      ))}
      <clipPath id="quay">
        <rect x={PAD.l} y={PAD.t} width={W - PAD.l - PAD.r} height={QUAY_H} />
      </clipPath>
      {/* ships an LLM put past the end of the quay are cut at its edge; the violation list says where they went */}
      <g clipPath="url(#quay)">
      {plan.map((a, i) => {
        const v = byId.get(a.vessel)
        if (!v) return null
        const wait = a.start - v.arrival
        const top = y(a.position)
        const h = y(a.position + v.length) - top
        const w = x(a.end) - x(a.start)
        const cls = [
          'ship',
          conflicted.has(a.vessel) ? 'bad' : '',
          highlight.has(a.vessel) ? 'changed' : '',
          selected === a.vessel ? 'sel' : '',
        ].join(' ')
        return (
          <g key={a.vessel} className={cls} onClick={() => onSelect(a.vessel)}>
            {wait > 0 && (
              <line x1={x(v.arrival)} x2={x(a.start)} y1={top + h / 2} y2={top + h / 2} className="wait" />
            )}
            <path d={`M${x(v.arrival)},${top + h / 2 - 5} l5,5 l-5,5 z`} className="arrival" />
            <rect
              x={x(a.start)}
              y={top + 1}
              width={Math.max(2, x(a.end) - x(a.start))}
              height={Math.max(2, h - 2)}
              rx="3"
              fill={PALETTE[i % PALETTE.length]}
            />
            {w > 34 && (
              <text x={x(a.start) + 5} y={top + 14} className="label">
                {w > 90 ? `${v.id} ${v.name.split(' (')[0]}` : v.id}
              </text>
            )}
            {h > 30 && w > 60 && (
              <text x={x(a.start) + 5} y={top + 27} className="sub">
                {a.cranes} QC · {a.end - a.start} h{wait > 0 && w > 130 ? ` · waited ${wait} h` : ''}
              </text>
            )}
          </g>
        )
      })}
      </g>
      <text x={PAD.l} y={PAD.t + QUAY_H + 26} className="tick">
        quay cranes in use (of {cranes})
      </text>
      {usage.map((u, h) => (
        <rect
          key={h}
          x={x(h)}
          y={cy(u)}
          width={Math.max(1, x(h + 1) - x(h) - 0.5)}
          height={PAD.t + QUAY_H + 34 + CRANE_H - cy(u)}
          className={u > cranes ? 'use over' : 'use'}
        />
      ))}
      <line x1={PAD.l} x2={W - PAD.r} y1={cy(cranes)} y2={cy(cranes)} className="cap" />
    </svg>
  )
}
