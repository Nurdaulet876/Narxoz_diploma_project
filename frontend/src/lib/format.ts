import type { Factor, RiskLevel, Role } from '../api/types'

export const ROLE: Record<Role, string> = { admin: 'Администратор', teacher: 'Преподаватель', student: 'Студент' }
export const LEVEL: Record<RiskLevel, string> = { low: 'Низкий', medium: 'Средний', high: 'Высокий', none: 'Нет данных' }
export const NOTE_KIND: Record<string, string> = { email: 'Письмо', call: 'Звонок', consultation: 'Консультация', extra_task: 'Доп. задание' }
export const NOTE_STATUS: Record<string, string> = { planned: 'Запланировано', done: 'Выполнено', cancelled: 'Отменено' }
export const TERMS = ['2026 весна', '2026 осень', '2027 весна']

export const pct = (p: number | null | undefined) => {
  if (p == null) return '—'
  if (p < 0.005) return '<1%'
  if (p > 0.995) return '>99%'
  return `${Math.round(p * 100)}%`
}
export const pct1 = (p: number | null | undefined) => (p == null ? '—' : `${(p * 100).toFixed(1)}%`)
export const fmtDate = (d: string) => new Date(d).toLocaleDateString('ru-RU', { day: 'numeric', month: 'short', year: 'numeric' })
export const fmtDateTime = (d: string) => new Date(d).toLocaleString('ru-RU', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
export const sinceText = (days: number | null) => (days == null ? '—' : days < 7 ? 'на этой неделе' : `${days} дн. назад`)

/** Подписи признаков модели (ключи совпадают с FEATURE_NAMES в backend/app/ml/features.py). */
export const FEATURE: Record<string, { label: string; fmt: (v: number) => string }> = {
  avg_clicks: { label: 'Клики в LMS в неделю', fmt: (v) => v.toFixed(0) },
  active_days_ratio: { label: 'Дней со входом в неделю', fmt: (v) => (v * 7).toFixed(1) },
  forum_per_week: { label: 'Активность на форуме (кликов в неделю)', fmt: (v) => v.toFixed(1) },
  quiz_per_week: { label: 'Работа с тестами (кликов в неделю)', fmt: (v) => v.toFixed(1) },
  activity_trend: { label: 'Динамика активности', fmt: (v) => `${v > 0 ? '+' : ''}${Math.round(v * 100)}%` },
  days_since_last: { label: 'Дней без активности', fmt: (v) => v.toFixed(0) },
  avg_score: { label: 'Средний балл за задания', fmt: (v) => v.toFixed(0) },
  n_scored: { label: 'Оценённых заданий', fmt: (v) => v.toFixed(0) },
  late_ratio: { label: 'Доля сданных с опозданием', fmt: (v) => `${Math.round(v * 100)}%` },
  missed_count: { label: 'Несданных заданий', fmt: (v) => v.toFixed(0) },
  weeks_observed: { label: 'Недель данных', fmt: (v) => v.toFixed(0) },
}

export const featureLabel = (k: string) => FEATURE[k]?.label ?? k

export function factorText(f: Factor): string {
  const d = FEATURE[f.feature]
  if (!d) return `${f.feature}: ${f.value}`
  return `${d.label}: ${d.fmt(f.value)} (в среднем ${d.fmt(f.mean)})`
}

/** Советы студенту по признакам, которые повышают его риск. */
export const ADVICE: Record<string, string> = {
  avg_clicks: 'Заходите в курс чаще: открывайте лекции, материалы и тесты каждую неделю.',
  active_days_ratio: 'Распределите занятия: 4–5 коротких сессий в неделю работают лучше одной длинной.',
  forum_per_week: 'Задайте вопрос на форуме курса — так разбираться быстрее.',
  quiz_per_week: 'Проходите тренировочные тесты — они показывают пробелы до экзамена.',
  activity_trend: 'Активность снижается — составьте план на оставшиеся недели.',
  days_since_last: 'Вернитесь к курсу сегодня: откройте материалы текущей недели.',
  avg_score: 'Повторите темы с низкими баллами и попросите консультацию у преподавателя.',
  n_scored: 'Сдавайте задания — без оценок сложно понять, как идут дела.',
  late_ratio: 'Ставьте себе личный дедлайн за 2 дня до официального.',
  missed_count: 'Сдайте пропущенные задания или договоритесь с преподавателем о пересдаче.',
  weeks_observed: 'Продолжайте заниматься — прогноз станет точнее с каждой неделей.',
}
