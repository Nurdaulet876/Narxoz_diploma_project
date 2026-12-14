import { cloneElement, isValidElement, useId, type ReactElement, type ReactNode } from 'react'
import type { UseQueryResult } from '@tanstack/react-query'
import type { FieldValues, Path, UseFormSetError } from 'react-hook-form'
import { ApiError, errorText } from '../api/client'
import type { RiskLevel, RiskStats } from '../api/types'
import { LEVEL, pct } from '../lib/format'

/* ---------- Формы ---------- */
export function Field({ label, error, children }: { label: string; error?: string; children: ReactElement }) {
  const id = useId()
  const child = isValidElement(children)
    ? cloneElement(children as ReactElement<Record<string, unknown>>, { id, 'aria-invalid': error ? 'true' : 'false', 'aria-describedby': error ? `${id}-e` : undefined })
    : children
  return (
    <div className="f">
      <label htmlFor={id}>{label}</label>
      {child}
      {error && <small className="err" id={`${id}-e`}>{error}</small>}
    </div>
  )
}

export const FormError = ({ message }: { message?: string }) => (message ? <div className="ferr" role="alert">{message}</div> : null)

/** Переносит ошибки сервера (422/409) в поля формы react-hook-form. */
export function applyServerErrors<T extends FieldValues>(e: unknown, setError: UseFormSetError<T>, known: string[]): string {
  if (e instanceof ApiError) {
    let mapped = false
    for (const [k, v] of Object.entries(e.details)) {
      if (known.includes(k)) { setError(k as Path<T>, { message: v }); mapped = true }
    }
    return mapped ? `${e.message}` : errorText(e)
  }
  return errorText(e)
}

/* ---------- Состояния ---------- */
export const Skeleton = ({ lines = 5 }: { lines?: number }) => (
  <div className="skel card" aria-busy="true" aria-label="Загрузка">{Array.from({ length: lines }, (_, i) => <i key={i} />)}</div>
)

export const Empty = ({ title, children }: { title: string; children?: ReactNode }) => (
  <div className="empty"><b>{title}</b>{children}</div>
)

export const ErrorBox = ({ error, onRetry }: { error: unknown; onRetry?: () => void }) => (
  <div className="errbox" role="alert">
    <div><b>Не удалось загрузить данные.</b><br /><span className="small">{errorText(error)}</span></div>
    {onRetry && <button className="btn" onClick={onRetry}>Повторить</button>}
  </div>
)

/** Показывает загрузку / ошибку / данные для useQuery. */
export function QueryView<T>({ q, children, lines }: { q: UseQueryResult<T>; children: (d: T) => ReactNode; lines?: number }) {
  if (q.isPending) return <Skeleton lines={lines} />
  if (q.isError) return <ErrorBox error={q.error} onRetry={() => q.refetch()} />
  return <>{children(q.data as T)}</>
}

export function Pager({ page, pages, total, size, onPage }: { page: number; pages: number; total: number; size: number; onPage: (p: number) => void }) {
  if (pages < 2) return <div className="pager"><span>Всего: {total}</span></div>
  return (
    <div className="pager">
      <span>Показано {(page - 1) * size + 1}–{Math.min(total, page * size)} из {total}</span>
      <div className="row">
        <button className="btn sm" disabled={page <= 1} onClick={() => onPage(page - 1)}>← Назад</button>
        <span>{page} / {pages}</span>
        <button className="btn sm" disabled={page >= pages} onClick={() => onPage(page + 1)}>Вперёд →</button>
      </div>
    </div>
  )
}

/* ---------- Риск ---------- */
export const RiskBadge = ({ level }: { level: RiskLevel }) => <span className={`bdg ${level}`}>{LEVEL[level]}</span>

export const RiskCell = ({ p, level }: { p: number | null; level: RiskLevel }) =>
  p == null ? <span className="mute">—</span> : (
    <div className="rc"><div className="meter"><i className={level} style={{ width: `${Math.round(p * 100)}%` }} /></div><b>{pct(p)}</b></div>
  )

export function DistBar({ stats }: { stats: RiskStats }) {
  const n = stats.n || 1
  const seg = (k: keyof RiskStats, color: string) =>
    stats[k] ? <i style={{ width: `${(stats[k] / n) * 100}%`, background: `var(--${color})` }} /> : null
  return (
    <>
      <div className="dist" role="img" aria-label={`Высокий риск ${stats.high}, средний ${stats.medium}, низкий ${stats.low}, без прогноза ${stats.none}`}>
        {seg('high', 'high')}{seg('medium', 'med')}{seg('low', 'low')}{seg('none', 'line')}
      </div>
      <div className="legend">
        <span><RiskBadge level="high" /> {stats.high}</span>
        <span><RiskBadge level="medium" /> {stats.medium}</span>
        <span><RiskBadge level="low" /> {stats.low}</span>
        {stats.none > 0 && <span><RiskBadge level="none" /> {stats.none}</span>}
      </div>
    </>
  )
}

export const Tile = ({ label, value, sub, accent }: { label: string; value: ReactNode; sub?: string; accent?: boolean }) => (
  <div className={`tile${accent ? ' m' : ''}`}><span>{label}</span><b>{value}</b><span>{sub}</span></div>
)

export const ModelNotReady = ({ admin }: { admin?: boolean }) => (
  <div className="notice">
    <b>Модель ещё не обучена.</b>{' '}
    Данные собираются, но прогнозов пока нет.{' '}
    {admin ? 'Обучите модель (backend/ml_training) и нажмите «Загрузить модель» на странице «Модель».' : 'Прогнозы появятся, когда администратор загрузит обученную модель.'}
  </div>
)
