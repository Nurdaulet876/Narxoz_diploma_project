import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { Link, useParams } from 'react-router-dom'
import type { z } from 'zod'
import { errorText } from '../api/client'
import { Enrollments } from '../api/endpoints'
import type { Activity, EnrollmentDetail, Note } from '../api/types'
import { useAuth } from '../auth/AuthContext'
import { Modal, useConfirm, useToast } from '../components/feedback'
import { usePageTitle } from '../components/Layout'
import { ActivityChart, FactorsCard, PredictionCard, RiskHistoryChart, WhatIf } from '../components/prediction'
import { applyServerErrors, Empty, Field, FormError, ModelNotReady, QueryView } from '../components/ui'
import { fmtDate, fmtDateTime, NOTE_KIND, NOTE_STATUS } from '../lib/format'
import { activitySchema, noteSchema } from '../lib/validation'

type ActForm = z.input<typeof activitySchema>
const ACT_FIELDS: [keyof ActForm, string][] = [
  ['week', 'Неделя курса'], ['clicks', 'Клики в LMS'], ['active_days', 'Дней со входом (0–7)'], ['forum_clicks', 'Клики на форуме'],
  ['quiz_clicks', 'Клики по тестам'], ['score', 'Балл за задание (0–100)'], ['submitted', 'Сдано заданий'], ['late', 'Из них с опозданием'], ['missed', 'Не сдано'],
]

function ActivityModal({ eid, rec, nextWeek, onClose, onSaved }: { eid: number; rec?: Activity; nextWeek: number; onClose: () => void; onSaved: () => void }) {
  const toast = useToast()
  const [formErr, setFormErr] = useState('')
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<ActForm>({
    resolver: zodResolver(activitySchema),
    defaultValues: rec ? { ...rec, score: rec.score ?? '' } : { week: nextWeek, clicks: '' as unknown as number, active_days: '' as unknown as number, forum_clicks: 0, quiz_clicks: 0, submitted: 0, late: 0, missed: 0, score: '' },
  })
  const onSubmit = handleSubmit(async (raw) => {
    setFormErr('')
    const d = activitySchema.parse(raw) // значения уже проверены резолвером; parse даёт выходной тип (score: number | null)
    try {
      if (rec) await Enrollments.updateActivity(rec.id, d)
      else await Enrollments.addActivity(eid, d)
      toast('Запись сохранена, прогноз пересчитан')
      onSaved(); onClose()
    } catch (e) { setFormErr(applyServerErrors(e, setError, ACT_FIELDS.map(([k]) => k))) }
  })
  return (
    <Modal title={rec ? `Неделя ${rec.week}: изменить запись` : 'Новая запись активности'} onClose={onClose}>
      <form onSubmit={onSubmit} noValidate>
        <FormError message={formErr} />
        <div className="f2">
          {ACT_FIELDS.map(([k, label]) => (
            <Field key={k} label={label} error={errors[k]?.message}><input type="number" inputMode="numeric" {...register(k)} /></Field>
          ))}
        </div>
        <p className="mute small" style={{ marginTop: 0 }}>Балл оставьте пустым, если на этой неделе не было задания.</p>
        <div className="mact">
          <button type="button" className="btn" onClick={onClose}>Отмена</button>
          <button type="submit" className="btn pri" disabled={isSubmitting}>{isSubmitting ? 'Сохранение…' : 'Сохранить'}</button>
        </div>
      </form>
    </Modal>
  )
}

function NoteModal({ eid, note, onClose, onSaved }: { eid: number; note?: Note; onClose: () => void; onSaved: () => void }) {
  const toast = useToast()
  const [formErr, setFormErr] = useState('')
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<z.infer<typeof noteSchema>>({
    resolver: zodResolver(noteSchema),
    defaultValues: { kind: (note?.kind as 'email') ?? 'email', status: (note?.status as 'planned') ?? 'planned', text: note?.text ?? '' },
  })
  const onSubmit = handleSubmit(async (d) => {
    setFormErr('')
    try {
      if (note) await Enrollments.updateNote(note.id, d)
      else await Enrollments.addNote(eid, d)
      toast(note ? 'Заметка обновлена' : 'Заметка добавлена')
      onSaved(); onClose()
    } catch (e) { setFormErr(applyServerErrors(e, setError, ['kind', 'status', 'text'])) }
  })
  return (
    <Modal title={note ? 'Изменить заметку' : 'Новая заметка'} onClose={onClose}>
      <form onSubmit={onSubmit} noValidate>
        <FormError message={formErr} />
        <div className="f2">
          <Field label="Тип" error={errors.kind?.message}><select {...register('kind')}>{Object.entries(NOTE_KIND).map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select></Field>
          <Field label="Статус" error={errors.status?.message}><select {...register('status')}>{Object.entries(NOTE_STATUS).map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select></Field>
        </div>
        <Field label="Текст (5–500 символов)" error={errors.text?.message}><textarea {...register('text')} /></Field>
        <div className="mact">
          <button type="button" className="btn" onClick={onClose}>Отмена</button>
          <button type="submit" className="btn pri" disabled={isSubmitting}>Сохранить</button>
        </div>
      </form>
    </Modal>
  )
}

function ActivityTable({ d, staff, refresh }: { d: EnrollmentDetail; staff: boolean; refresh: () => void }) {
  const [modal, setModal] = useState<{ rec?: Activity } | null>(null)
  const confirm = useConfirm()
  const toast = useToast()
  const next = Math.max(0, ...d.activities.map((a) => a.week)) + 1
  return (
    <div className="card">
      <div className="row sp" style={{ marginBottom: 10 }}>
        <h2 style={{ margin: 0 }}>Активность по неделям</h2>
        {staff && <button className="btn" onClick={() => setModal({})}>+ Запись</button>}
      </div>
      {d.activities.length === 0 ? <Empty title="Записей пока нет"><br />Импортируйте CSV из LMS или добавьте запись вручную</Empty> : (
        <div className="scroll">
          <table className="t">
            <thead><tr><th>Неделя</th><th className="n">Клики</th><th className="n">Дни входа</th><th className="n">Форум</th><th className="n">Тесты</th><th className="n">Сдано</th><th className="n">С опозданием</th><th className="n">Не сдано</th><th className="n">Балл</th>{staff && <th><span className="sr">Действия</span></th>}</tr></thead>
            <tbody>
              {d.activities.map((a) => (
                <tr key={a.id}>
                  <td>Неделя {a.week}</td>
                  {[a.clicks, a.active_days, a.forum_clicks, a.quiz_clicks, a.submitted, a.late, a.missed, a.score ?? '—'].map((v, i) => <td key={i} className="n">{v}</td>)}
                  {staff && (
                    <td className="acts">
                      <button className="btn sm" aria-label={`Изменить неделю ${a.week}`} onClick={() => setModal({ rec: a })}>Изменить</button>{' '}
                      <button className="btn sm danger" aria-label={`Удалить неделю ${a.week}`} onClick={() => confirm({
                        title: 'Удалить запись активности?', ok: 'Удалить', text: `Неделя ${a.week} будет удалена, прогноз пересчитается без неё.`,
                        action: async () => { await Enrollments.removeActivity(a.id); refresh(); toast('Запись удалена') },
                      })}>Удалить</button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {modal && <ActivityModal eid={d.enrollment_id} rec={modal.rec} nextWeek={next} onClose={() => setModal(null)} onSaved={refresh} />}
    </div>
  )
}

function NotesCard({ d, refresh }: { d: EnrollmentDetail; refresh: () => void }) {
  const [modal, setModal] = useState<{ note?: Note } | null>(null)
  const confirm = useConfirm()
  const toast = useToast()
  return (
    <div className="card">
      <div className="row sp" style={{ marginBottom: 6 }}>
        <h2 style={{ margin: 0 }}>Вмешательства и заметки</h2>
        <button className="btn" onClick={() => setModal({})}>+ Заметка</button>
      </div>
      {d.notes.length === 0 ? <Empty title="Заметок пока нет"><br />Фиксируйте письма, звонки и консультации — так видно, помогло ли вмешательство</Empty> : (
        <ul className="nl">
          {d.notes.map((n) => (
            <li key={n.id}>
              <div className="row sp">
                <div className="row">
                  <span className="bdg plain none">{NOTE_KIND[n.kind]}</span>
                  <span className={`bdg plain ${n.status === 'done' ? 'low' : n.status === 'cancelled' ? 'none' : 'medium'}`}>{NOTE_STATUS[n.status]}</span>
                  <span className="mute small">{fmtDateTime(n.created_at)} · {n.author_name ?? '—'}</span>
                </div>
                <div className="row">
                  <button className="btn sm" onClick={() => setModal({ note: n })}>Изменить</button>
                  <button className="btn sm danger" onClick={() => confirm({ title: 'Удалить заметку?', ok: 'Удалить', text: 'Действие необратимо.', action: async () => { await Enrollments.removeNote(n.id); refresh(); toast('Заметка удалена') } })}>Удалить</button>
                </div>
              </div>
              <p style={{ margin: '8px 0 0' }}>{n.text}</p>
            </li>
          ))}
        </ul>
      )}
      {modal && <NoteModal eid={d.enrollment_id} note={modal.note} onClose={() => setModal(null)} onSaved={refresh} />}
    </div>
  )
}

export function EnrollmentPage() {
  const id = Number(useParams().id)
  const { user } = useAuth()
  const staff = user?.role !== 'student'
  const qc = useQueryClient()
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  const q = useQuery({ queryKey: ['enrollment', id], queryFn: () => Enrollments.get(id) })
  usePageTitle(q.data?.student.full_name ?? 'Студент')
  const refresh = () => {
    qc.invalidateQueries({ queryKey: ['enrollment', id] })
    qc.invalidateQueries({ queryKey: ['whatif', id] })
    qc.invalidateQueries({ queryKey: ['students'] })
  }
  const recalc = async () => {
    setBusy(true)
    try { await Enrollments.predict(id); refresh(); toast('Прогноз пересчитан') } catch (e) { toast(errorText(e), true) } finally { setBusy(false) }
  }
  return (
    <QueryView q={q}>
      {(d) => (
        <>
          <div className="card">
            <p className="small" style={{ margin: '0 0 6px' }}>
              {staff ? <Link className="link" to={`/courses/${d.course.id}`}>← {d.course.code} · {d.course.title}</Link> : <Link className="link" to="/me">← Мой прогноз</Link>}
            </p>
            <h2 style={{ margin: 0, fontSize: 26 }}>{d.student.full_name}</h2>
            <p className="mute" style={{ margin: '6px 0 0' }}>{d.student.email} · {d.course.code} {d.course.title} · записан {fmtDate(d.enrolled_at)}</p>
          </div>
          {!d.model_ready && <ModelNotReady admin={user?.role === 'admin'} />}
          <div className="g2">
            <PredictionCard p={d.prediction} modelReady={d.model_ready} onRecalc={staff ? recalc : undefined} busy={busy} />
            <FactorsCard p={d.prediction} student={!staff} />
          </div>
          <div className="g2">
            <div className="card"><h2>Активность в LMS</h2><ActivityChart activities={d.activities} avg={d.weekly_avg_clicks} /></div>
            <div className="card"><h2>Динамика прогноза</h2><RiskHistoryChart history={d.history} /></div>
          </div>
          {d.model_ready && d.activities.length > 0 && <WhatIf enrollmentId={id} missed={d.features?.missed_count ?? 0} />}
          <ActivityTable d={d} staff={staff} refresh={refresh} />
          {staff && <NotesCard d={d} refresh={refresh} />}
        </>
      )}
    </QueryView>
  )
}
