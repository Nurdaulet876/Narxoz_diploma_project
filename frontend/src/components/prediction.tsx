import { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Enrollments } from '../api/endpoints'
import type { Activity, Prediction, WhatIfInput } from '../api/types'
import { ADVICE, factorText, fmtDateTime, pct } from '../lib/format'
import { Gauge, LineChart } from './charts'
import { Empty, ErrorBox, RiskBadge } from './ui'

export function PredictionCard({ p, modelReady, onRecalc, busy }: { p: Prediction | null; modelReady: boolean; onRecalc?: () => void; busy?: boolean }) {
  return (
    <div className="card">
      <div className="row sp">
        <h2>Прогноз</h2>
        {onRecalc && modelReady && <button className="btn sm" onClick={onRecalc} disabled={busy}>Пересчитать</button>}
      </div>
      {!p ? (
        <Empty title={modelReady ? 'Недостаточно данных для прогноза' : 'Модель ещё не обучена'}>
          <br />{modelReady ? 'Добавьте записи активности или импортируйте CSV из LMS' : 'Прогноз появится после загрузки обученной модели'}
        </Empty>
      ) : (
        <div className="gauge">
          <Gauge p={p.probability} level={p.risk_level} />
          <div>
            <div className="pct">{pct(p.probability)}</div>
            <p className="mute small" style={{ margin: '4px 0 10px' }}>вероятность не сдать курс</p>
            <RiskBadge level={p.risk_level} />
            <p className="mute small" style={{ margin: '12px 0 0' }}>Модель {p.model_version} · данные до недели {p.week} · {fmtDateTime(p.created_at)}</p>
          </div>
        </div>
      )}
    </div>
  )
}

export function FactorsCard({ p, student }: { p: Prediction | null; student?: boolean }) {
  if (!p) return null
  const max = Math.max(0.01, ...p.factors.map((f) => Math.abs(f.contribution)))
  const up = p.factors.filter((f) => f.contribution > 0)
  const down = p.factors.filter((f) => f.contribution < 0)
  const item = (f: Prediction['factors'][number]) => (
    <li key={f.feature} className={f.contribution > 0 ? 'up' : 'dn'}>
      <span>{factorText(f)}</span>
      <span className="bar" aria-hidden="true"><i style={{ width: `${Math.round((Math.abs(f.contribution) / max) * 100)}%` }} /></span>
    </li>
  )
  return (
    <div className="card">
      <h2>{student ? 'Что влияет на ваш прогноз' : 'Почему такой прогноз'}</h2>
      {p.factors.length === 0 ? <p className="mute small">Модель не передала данные для объяснения (нет feature_means в model_meta.json).</p> : (
        <>
          <h3 className="h3">Повышают риск</h3>
          {up.length ? <ul className="fac">{up.map(item)}</ul> : <p className="mute small">Значимых факторов риска нет</p>}
          <h3 className="h3">Снижают риск</h3>
          {down.length ? <ul className="fac">{down.map(item)}</ul> : <p className="mute small">—</p>}
          <p className="mute small" style={{ marginBottom: 0 }}>«В среднем» — среднее значение по обучающей выборке модели.</p>
        </>
      )}
    </div>
  )
}

export function RecommendationsCard({ p }: { p: Prediction | null }) {
  if (!p) return null
  const up = p.factors.filter((f) => f.contribution > 0).slice(0, 4)
  return (
    <div className="card">
      <h2>Рекомендации</h2>
      {up.length ? (
        <ol className="reco">{up.map((f) => <li key={f.feature}><b>{factorText(f)}.</b> {ADVICE[f.feature]}</li>)}</ol>
      ) : <p>Вы идёте в хорошем темпе — продолжайте в том же духе.</p>}
    </div>
  )
}

export function ActivityChart({ activities, avg, who = 'Студент' }: { activities: Activity[]; avg: (number | null)[]; who?: string }) {
  if (!activities.length) return <Empty title="Нет данных об активности" />
  const n = Math.max(avg.length, ...activities.map((a) => a.week))
  const me = Array.from({ length: n }, (_, i) => activities.find((a) => a.week === i + 1)?.clicks ?? null)
  const avgFull = Array.from({ length: n }, (_, i) => avg[i] ?? null)
  return (
    <>
      <LineChart label="Клики по неделям в сравнении со средним по курсу" labels={me.map((_, i) => `Н${i + 1}`)}
        series={[{ values: avgFull, cls: 'avg' }, { values: me, cls: 'me' }]} />
      <div className="legend"><span><i />{who}</span><span><i className="avg" />Среднее по курсу</span></div>
    </>
  )
}

export function RiskHistoryChart({ history }: { history: Prediction[] }) {
  const byWeek = new Map<number, Prediction>()
  history.forEach((h) => byWeek.set(h.week, h))
  const pts = [...byWeek.values()].sort((a, b) => a.week - b.week)
  if (pts.length < 2) return <Empty title="История появится после нескольких пересчётов" />
  return (
    <>
      <LineChart label="Вероятность риска по неделям" labels={pts.map((p) => `Н${p.week}`)} series={[{ values: pts.map((p) => Math.round(p.probability * 100)), cls: 'risk' }]} yMax={100} unit="%" bands />
      <div className="legend"><span><i className="risk" />Вероятность риска</span><span>фон: до 40% низкий · 40–70% средний · выше 70% высокий</span></div>
    </>
  )
}

export function WhatIf({ enrollmentId, missed }: { enrollmentId: number; missed: number }) {
  const [params, setParams] = useState<WhatIfInput>({ extra_clicks: 0, submit_missed: 0, score_boost: 0, back_to_study: false })
  const [debounced, setDebounced] = useState(params)
  useEffect(() => { const t = setTimeout(() => setDebounced(params), 250); return () => clearTimeout(t) }, [params])
  const q = useQuery({ queryKey: ['whatif', enrollmentId, debounced], queryFn: () => Enrollments.whatIf(enrollmentId, debounced), placeholderData: (prev) => prev })
  const set = (k: keyof WhatIfInput, v: number | boolean) => setParams((p) => ({ ...p, [k]: v }))
  const d = q.data
  const delta = d ? Math.round((d.simulated - d.current) * 100) : 0
  return (
    <div className="card">
      <h2>Симулятор «что если»</h2>
      <p className="mute small" style={{ margin: '-4px 0 14px' }}>Двигайте ползунки — обученная модель пересчитает риск для изменённого поведения.</p>
      <div className="g2">
        <div>
          <div className="f"><label htmlFor="wi-c">Добавить кликов в неделю: +{params.extra_clicks}</label>
            <input id="wi-c" type="range" min={0} max={100} step={5} value={params.extra_clicks} onChange={(e) => set('extra_clicks', +e.target.value)} /></div>
          <div className="f"><label htmlFor="wi-m">Сдать пропущенные задания: {params.submit_missed} из {missed}</label>
            <input id="wi-m" type="range" min={0} max={missed} step={1} value={params.submit_missed} disabled={!missed} onChange={(e) => set('submit_missed', +e.target.value)} /></div>
          <div className="f"><label htmlFor="wi-s">Повысить баллы за задания на: +{params.score_boost}</label>
            <input id="wi-s" type="range" min={0} max={40} step={5} value={params.score_boost} onChange={(e) => set('score_boost', +e.target.value)} /></div>
          <label className="chk"><input type="checkbox" checked={params.back_to_study} onChange={(e) => set('back_to_study', e.target.checked)} /> Вернуться к занятиям на последней неделе</label>
        </div>
        <div className="wires" aria-live="polite">
          {q.isError ? <ErrorBox error={q.error} /> : !d ? <span className="mute">Расчёт…</span> : (
            <>
              <span className="mute small">Сейчас</span>
              <div className="row"><b className="pct sm">{pct(d.current)}</b><RiskBadge level={d.current_level} /></div>
              <span className="mute small" style={{ marginTop: 8 }}>После изменений</span>
              <div className="row"><b className="pct">{pct(d.simulated)}</b><RiskBadge level={d.simulated_level} /></div>
              <p className={delta < 0 ? 'good' : delta > 0 ? 'bad' : 'mute'} style={{ margin: '8px 0 0' }}>
                {delta === 0 ? 'Без изменений' : `${delta < 0 ? 'Риск ниже' : 'Риск выше'} на ${Math.abs(delta)} п.п.`}
              </p>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
