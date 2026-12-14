import { useEffect, useRef, useState } from 'react'
import type { RiskLevel } from '../api/types'

export interface Series { values: (number | null)[]; cls: 'me' | 'avg' | 'risk' | 'acc' }

/** Линейный график на SVG, рисуется по реальной ширине контейнера. */
export function LineChart({ labels, series, yMax, unit = '', bands, label }: {
  labels: string[]; series: Series[]; yMax?: number; unit?: string; bands?: boolean; label: string
}) {
  const ref = useRef<HTMLDivElement>(null)
  const [size, setSize] = useState({ w: 0, h: 0 })
  useEffect(() => {
    const el = ref.current
    if (!el) return
    const ro = new ResizeObserver(([e]) => setSize({ w: e.contentRect.width, h: e.contentRect.height }))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  const { w: W, h: H } = size
  const pl = 46, pr = 14, pt = 12, pb = 30
  const iw = Math.max(0, W - pl - pr), ih = Math.max(0, H - pt - pb), n = labels.length
  const all = series.flatMap((s) => s.values).filter((v): v is number => v != null)
  const ym = yMax ?? Math.max(10, ...all) * 1.12
  const X = (i: number) => pl + (n < 2 ? iw / 2 : (i * iw) / (n - 1))
  const Y = (v: number) => pt + ih - (v / ym) * ih
  const step = Math.max(1, Math.ceil(n / (W < 520 ? 5 : 11)))

  return (
    <div className="fig" ref={ref} role="img" aria-label={label}>
      {W > 0 && (
        <svg>
          {bands && ([['low', 0, 40], ['medium', 40, 70], ['high', 70, 100]] as const).map(([c, a, b]) => (
            <rect key={c} className={`bnd ${c}`} x={pl} width={iw} y={Y(b)} height={Y(a) - Y(b)} />
          ))}
          {[0, 1, 2, 3, 4].map((k) => {
            const v = (ym * k) / 4
            return (
              <g key={k}>
                <line className="gl" x1={pl} x2={W - pr} y1={Y(v)} y2={Y(v)} />
                <text className="tk" x={pl - 8} y={Y(v) + 4} textAnchor="end">{Math.round(v)}{unit}</text>
              </g>
            )
          })}
          {labels.map((l, i) => i % step === 0 && <text key={i} className="tk" x={X(i)} y={H - 8} textAnchor="middle">{l}</text>)}
          {series.map((s, si) => {
            let d = '', pen = false
            s.values.forEach((v, i) => {
              if (v == null) { pen = false; return }
              d += `${pen ? 'L' : 'M'}${X(i).toFixed(1)} ${Y(v).toFixed(1)}`
              pen = true
            })
            return (
              <g key={si}>
                <path className={`ln ${s.cls}`} d={d} />
                {s.cls !== 'avg' && s.values.map((v, i) => v != null && <circle key={i} className={`dot ${s.cls}`} cx={X(i)} cy={Y(v)} r={3.5} />)}
              </g>
            )
          })}
        </svg>
      )}
    </div>
  )
}

export function Gauge({ p, level }: { p: number; level: RiskLevel }) {
  return (
    <svg viewBox="0 0 200 112" aria-hidden="true">
      <path className="ga-bg" d="M16 100 A84 84 0 0 1 184 100" />
      <path className={`ga-v ${level}`} d="M16 100 A84 84 0 0 1 184 100" pathLength={100} strokeDasharray={`${Math.max(0.5, p * 100).toFixed(1)} 100`} />
    </svg>
  )
}
