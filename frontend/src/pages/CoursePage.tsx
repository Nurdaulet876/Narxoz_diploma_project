import { useEffect, useRef, useState } from 'react'
import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { Link, useNavigate, useParams } from 'react-router-dom'
import type { z } from 'zod'
import { errorText } from '../api/client'
import { Courses, Enrollments } from '../api/endpoints'
import type { CourseDetail, ImportResult } from '../api/types'
import { LineChart } from '../components/charts'
import { Modal, useConfirm, useToast } from '../components/feedback'
import { usePageTitle } from '../components/Layout'
import { applyServerErrors, DistBar, Empty, Field, FormError, Pager, QueryView, RiskBadge, RiskCell, Tile } from '../components/ui'
import { sinceText } from '../lib/format'
import { enrollSchema } from '../lib/validation'
import { CourseModal, useDebounced } from './CoursesPage'

const CSV_COLUMNS = 'email,name,week,clicks,active_days,forum_clicks,quiz_clicks,submitted,late,missed,score'

function ImportModal({ courseId, onClose }: { courseId: number; onClose: () => void }) {
  const qc = useQueryClient()
  const fileRef = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<ImportResult | null>(null)

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!file) { setErr('Выберите CSV-файл'); return }
    if (file.size > 2_000_000) { setErr('Файл больше 2 МБ'); return }
    setBusy(true); setErr('')
    try {
      const r = await Courses.importCsv(courseId, file)
      setResult(r)
      qc.invalidateQueries({ queryKey: ['course', courseId] })
      qc.invalidateQueries({ queryKey: ['students', courseId] })
    } catch (ex) {
      setErr(errorText(ex))
    } finally { setBusy(false) }
  }

  if (result) return (
    <Modal title="Импорт завершён" onClose={onClose}>
      <p>Загружено строк: <b>{result.rows_ok}</b> · с ошибками: <b>{result.rows_failed}</b><br />
        Студентов обновлено: {result.students_updated}, новых: {result.students_created}.{' '}
        {result.model_ready ? <>Прогнозов пересчитано: {result.predictions_updated}{result.new_high_risk ? <>, в зону высокого риска перешли: <b>{result.new_high_risk}</b></> : null}.</>
          : <>Модель не обучена — прогнозы появятся после её загрузки.</>}</p>
      {result.errors.length > 0 && <><h3 className="h3">Пропущенные строки</h3><ul className="small">{result.errors.map((x) => <li key={x}>{x}</li>)}</ul></>}
      <div className="mact"><button className="btn pri" onClick={onClose}>Готово</button></div>
    </Modal>
  )

  return (
    <Modal title="Импорт активности из LMS" onClose={onClose}>
      <form onSubmit={submit} noValidate>
        <FormError message={err} />
        <p className="small" style={{ marginTop: 0 }}>Загрузите экспорт из Moodle или Canvas (журнал действий и оценки), приведённый к формату CSV (UTF-8):</p>
        <pre className="code">{CSV_COLUMNS}</pre>
        <p className="small mute">Одна строка — одна неделя одного студента. Новые студенты создаются автоматически (временный пароль study123). Пример: <code>sample-data/lms_export_example.csv</code>.</p>
        <Field label="CSV-файл, до 2 МБ"><input ref={fileRef} type="file" accept=".csv,text/csv" onChange={(e) => setFile(e.target.files?.[0] ?? null)} /></Field>
        <div className="mact">
          <button type="button" className="btn" onClick={onClose}>Отмена</button>
          <button type="submit" className="btn pri" disabled={busy}>{busy ? 'Загрузка…' : 'Импортировать'}</button>
        </div>
      </form>
    </Modal>
  )
}

function EnrollModal({ courseId, onClose }: { courseId: number; onClose: () => void }) {
  const qc = useQueryClient()
  const toast = useToast()
  const [formErr, setFormErr] = useState('')
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<z.infer<typeof enrollSchema>>({ resolver: zodResolver(enrollSchema) })
  const onSubmit = handleSubmit(async (d) => {
    setFormErr('')
    try {
      await Courses.enroll(courseId, d.email, d.full_name)
      qc.invalidateQueries({ queryKey: ['students', courseId] })
      qc.invalidateQueries({ queryKey: ['course', courseId] })
      toast('Студент добавлен на курс')
      onClose()
    } catch (e) { setFormErr(applyServerErrors(e, setError, ['email', 'full_name'])) }
  })
  return (
    <Modal title="Добавить студента на курс" onClose={onClose}>
      <form onSubmit={onSubmit} noValidate>
        <FormError message={formErr} />
        <Field label="Email студента" error={errors.email?.message}><input type="email" autoComplete="off" {...register('email')} /></Field>
        <Field label="Имя и фамилия (только для нового студента)" error={errors.full_name?.message}><input {...register('full_name')} /></Field>
        <p className="mute small" style={{ marginTop: 0 }}>Если студента ещё нет в системе, будет создана учётная запись с временным паролем study123.</p>
        <div className="mact">
          <button type="button" className="btn" onClick={onClose}>Отмена</button>
          <button type="submit" className="btn pri" disabled={isSubmitting}>Добавить</button>
        </div>
      </form>
    </Modal>
  )
}

function ExportModal({ courseId, onClose }: { courseId: number; onClose: () => void }) {
  const q = useQuery({ queryKey: ['export', courseId], queryFn: () => Courses.exportCsv(courseId), gcTime: 0 })
  const toast = useToast()
  const download = () => {
    const url = URL.createObjectURL(new Blob(['﻿' + (q.data ?? '')], { type: 'text/csv;charset=utf-8' }))
    const a = document.createElement('a')
    a.href = url; a.download = `course_${courseId}_predictions.csv`; a.click()
    URL.revokeObjectURL(url)
  }
  return (
    <Modal title="Экспорт прогнозов (CSV)" onClose={onClose}>
      <QueryView q={q} lines={3}>
        {(csv) => (
          <>
            <Field label="Содержимое"><textarea className="mono" readOnly value={csv} /></Field>
            <div className="mact">
              <button className="btn" onClick={() => navigator.clipboard.writeText(csv).then(() => toast('Скопировано'), () => toast('Не удалось скопировать', true))}>Скопировать</button>
              <button className="btn pri" onClick={download}>Скачать .csv</button>
            </div>
          </>
        )}
      </QueryView>
    </Modal>
  )
}

function StudentsTable({ courseId }: { courseId: number }) {
  const [search, setSearch] = useState('')
  const [risk, setRisk] = useState('')
  const [sort, setSort] = useState('risk_desc')
  const [page, setPage] = useState(1)
  const s = useDebounced(search)
  const qc = useQueryClient()
  const toast = useToast()
  const confirm = useConfirm()
  useEffect(() => setPage(1), [s, risk, sort])
  const q = useQuery({ queryKey: ['students', courseId, s, risk, sort, page], queryFn: () => Courses.students(courseId, { search: s, risk, sort, page }), placeholderData: keepPreviousData })
  const filtered = Boolean(search || risk)
  return (
    <div className="card">
      <h2>Студенты</h2>
      <div className="tools">
        <input className="grow" type="search" placeholder="Поиск по имени или email" aria-label="Поиск студентов" value={search} onChange={(e) => setSearch(e.target.value)} />
        <select aria-label="Фильтр по риску" value={risk} onChange={(e) => setRisk(e.target.value)}>
          <option value="">Любой риск</option><option value="high">Высокий</option><option value="medium">Средний</option><option value="low">Низкий</option><option value="none">Нет прогноза</option>
        </select>
        <select aria-label="Сортировка" value={sort} onChange={(e) => setSort(e.target.value)}>
          <option value="risk_desc">Сначала высокий риск</option><option value="risk_asc">Сначала низкий риск</option><option value="name">По имени</option><option value="score">По баллу (возр.)</option>
        </select>
      </div>
      <div style={{ marginTop: 14 }}>
        <QueryView q={q}>
          {(d) => d.items.length === 0 ? (
            <Empty title={filtered ? 'Никого не найдено' : 'На курсе пока нет студентов'}>
              <br />{filtered ? 'Измените поиск или фильтр риска' : 'Импортируйте CSV из LMS или добавьте студента вручную'}
            </Empty>
          ) : (
            <>
              <table className="t stack">
                <thead><tr><th>Студент</th><th>Вероятность риска</th><th>Уровень</th><th className="n">Ср. балл</th><th className="n">Клики/нед</th><th>Последний вход</th><th><span className="sr">Действия</span></th></tr></thead>
                <tbody>
                  {d.items.map((r) => (
                    <tr key={r.enrollment_id}>
                      <td data-label="Студент"><Link className="link" to={`/enrollments/${r.enrollment_id}`}>{r.full_name}</Link><div className="mute small">{r.email}</div></td>
                      <td data-label="Риск"><RiskCell p={r.probability} level={r.risk_level} /></td>
                      <td data-label="Уровень"><RiskBadge level={r.risk_level} /></td>
                      <td data-label="Ср. балл" className="n">{r.avg_score == null ? '—' : Math.round(r.avg_score)}</td>
                      <td data-label="Клики/нед" className="n">{r.avg_clicks == null ? '—' : Math.round(r.avg_clicks)}</td>
                      <td data-label="Последний вход">{sinceText(r.days_since_last)}</td>
                      <td className="acts">
                        <button className="btn sm danger" aria-label={`Исключить ${r.full_name} с курса`} onClick={() => confirm({
                          title: 'Исключить студента с курса?', ok: 'Исключить',
                          text: `${r.full_name}: активность, прогнозы и заметки по этому курсу будут удалены. Учётная запись сохранится.`,
                          action: async () => {
                            await Enrollments.remove(r.enrollment_id)
                            await qc.invalidateQueries({ queryKey: ['students', courseId] })
                            qc.invalidateQueries({ queryKey: ['course', courseId] })
                            toast('Студент исключён')
                          },
                        })}>Исключить</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <Pager {...d} onPage={setPage} />
            </>
          )}
        </QueryView>
      </div>
    </div>
  )
}

function Header({ c, onAction }: { c: CourseDetail; onAction: (a: string) => void }) {
  return (
    <div className="card">
      <p className="small" style={{ margin: '0 0 6px' }}><Link className="link" to="/courses">← Все курсы</Link></p>
      <div className="row sp" style={{ alignItems: 'flex-start' }}>
        <div>
          <h2 style={{ margin: 0, fontSize: 26 }}>{c.title}</h2>
          <p className="mute" style={{ margin: '6px 0 0' }}>{c.code} · {c.lms} · {c.term} · {c.teacher_name} · {c.stats.n} студентов · данные до недели {c.max_week || '—'}</p>
        </div>
        <div className="row">
          <button className="btn accent" onClick={() => onAction('import')}>Импорт из LMS</button>
          <button className="btn" onClick={() => onAction('recalc')}>Пересчитать прогнозы</button>
          <button className="btn" onClick={() => onAction('enroll')}>+ Студент</button>
          <button className="btn" onClick={() => onAction('export')}>Экспорт</button>
          <button className="btn" onClick={() => onAction('edit')}>Изменить</button>
          <button className="btn danger" onClick={() => onAction('delete')}>Удалить</button>
        </div>
      </div>
    </div>
  )
}

export function CoursePage() {
  const id = Number(useParams().id)
  const q = useQuery({ queryKey: ['course', id], queryFn: () => Courses.get(id) })
  usePageTitle(q.data?.code ?? 'Курс')
  const [modal, setModal] = useState<string | null>(null)
  const qc = useQueryClient()
  const toast = useToast()
  const confirm = useConfirm()
  const nav = useNavigate()

  const onAction = async (a: string) => {
    const c = q.data!
    if (a === 'recalc') {
      try {
        const r = await Courses.recalculate(id)
        toast(`Пересчитано прогнозов: ${r.updated}. Новых в зоне высокого риска: ${r.new_high_risk}`)
        qc.invalidateQueries({ queryKey: ['course', id] }); qc.invalidateQueries({ queryKey: ['students', id] })
      } catch (e) { toast(errorText(e), true) }
    } else if (a === 'delete') {
      confirm({
        title: `Удалить курс ${c.code}?`, ok: 'Удалить курс',
        text: `Будут удалены записи о ${c.stats.n} студентах, их активность, прогнозы и заметки. Действие необратимо.`,
        action: async () => { await Courses.remove(id); qc.invalidateQueries({ queryKey: ['courses'] }); toast('Курс удалён'); nav('/courses') },
      })
    } else setModal(a)
  }

  return (
    <QueryView q={q}>
      {(c) => (
        <>
          <Header c={c} onAction={onAction} />
          <div className="g2">
            <div className="card">
              <h2>Распределение риска</h2>
              <DistBar stats={c.stats} />
              <div className="tiles" style={{ marginTop: 18 }}>
                <Tile label="Высокий" value={c.stats.high} sub="студентов" accent />
                <Tile label="Средний" value={c.stats.medium} sub="студентов" />
                <Tile label="Низкий" value={c.stats.low} sub="студентов" />
              </div>
            </div>
            <div className="card">
              <h2>Средняя активность по неделям</h2>
              {c.weekly_avg_clicks.length ? (
                <>
                  <LineChart label="Средние клики на студента по неделям" labels={c.weekly_avg_clicks.map((_, i) => `Н${i + 1}`)} series={[{ values: c.weekly_avg_clicks, cls: 'me' }]} />
                  <div className="legend"><span><i />Клики на одного студента</span></div>
                </>
              ) : <Empty title="Нет данных об активности"><br />Импортируйте CSV из LMS</Empty>}
            </div>
          </div>
          <StudentsTable courseId={id} />
          {modal === 'import' && <ImportModal courseId={id} onClose={() => setModal(null)} />}
          {modal === 'enroll' && <EnrollModal courseId={id} onClose={() => setModal(null)} />}
          {modal === 'export' && <ExportModal courseId={id} onClose={() => setModal(null)} />}
          {modal === 'edit' && <CourseModal course={c} onClose={() => setModal(null)} />}
        </>
      )}
    </QueryView>
  )
}
