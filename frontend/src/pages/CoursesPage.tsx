import { useEffect, useState } from 'react'
import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { Link, useNavigate } from 'react-router-dom'
import type { z } from 'zod'
import { Admin, Courses } from '../api/endpoints'
import type { Course } from '../api/types'
import { useAuth } from '../auth/AuthContext'
import { usePageTitle } from '../components/Layout'
import { Modal, useConfirm, useToast } from '../components/feedback'
import { applyServerErrors, Empty, Field, FormError, Pager, QueryView } from '../components/ui'
import { TERMS } from '../lib/format'
import { courseSchema } from '../lib/validation'

export function useDebounced<T>(value: T, ms = 300): T {
  const [v, setV] = useState(value)
  useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t) }, [value, ms])
  return v
}

type CourseForm = z.infer<typeof courseSchema>

export function CourseModal({ course, onClose }: { course?: Course; onClose: () => void }) {
  const { user } = useAuth()
  const isAdmin = user?.role === 'admin'
  const qc = useQueryClient()
  const toast = useToast()
  const nav = useNavigate()
  const [formErr, setFormErr] = useState('')
  const teachers = useQuery({ queryKey: ['teachers'], queryFn: Admin.teachers, enabled: isAdmin })
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<CourseForm>({
    resolver: zodResolver(courseSchema),
    defaultValues: { code: course?.code ?? '', title: course?.title ?? '', lms: (course?.lms as 'Moodle' | 'Canvas') ?? 'Moodle',
      term: course?.term ?? TERMS[1], teacher_id: course ? String(course.teacher_id) : '' },
  })
  const onSubmit = handleSubmit(async (d) => {
    if (isAdmin && !d.teacher_id) { setError('teacher_id', { message: 'Выберите преподавателя' }); return }
    setFormErr('')
    const body = { ...d, teacher_id: d.teacher_id ? Number(d.teacher_id) : null }
    try {
      const saved = course ? await Courses.update(course.id, body) : await Courses.create(body)
      await qc.invalidateQueries({ queryKey: ['courses'] })
      await qc.invalidateQueries({ queryKey: ['course', saved.id] })
      toast(course ? 'Курс обновлён' : 'Курс создан')
      onClose()
      if (!course) nav(`/courses/${saved.id}`)
    } catch (e) {
      setFormErr(applyServerErrors(e, setError, ['code', 'title', 'lms', 'term', 'teacher_id']))
    }
  })
  return (
    <Modal title={course ? 'Изменить курс' : 'Новый курс'} onClose={onClose}>
      <form onSubmit={onSubmit} noValidate>
        <FormError message={formErr} />
        <Field label="Код курса (как в OULAD: AAA-2014J)" error={errors.code?.message}><input autoComplete="off" style={{ textTransform: 'uppercase' }} {...register('code')} /></Field>
        <Field label="Название" error={errors.title?.message}><input {...register('title')} /></Field>
        <div className="f2">
          <Field label="LMS" error={errors.lms?.message}><select {...register('lms')}><option>Moodle</option><option>Canvas</option></select></Field>
          <Field label="Семестр" error={errors.term?.message}><select {...register('term')}>{TERMS.map((t) => <option key={t}>{t}</option>)}</select></Field>
        </div>
        {isAdmin && (
          <Field label="Преподаватель" error={errors.teacher_id?.message}>
            <select {...register('teacher_id')}>
              <option value="">— выберите —</option>
              {teachers.data?.map((t) => <option key={t.id} value={t.id}>{t.full_name}</option>)}
            </select>
          </Field>
        )}
        <div className="mact">
          <button type="button" className="btn" onClick={onClose}>Отмена</button>
          <button type="submit" className="btn pri" disabled={isSubmitting}>{isSubmitting ? 'Сохранение…' : 'Сохранить'}</button>
        </div>
      </form>
    </Modal>
  )
}

export function CoursesPage() {
  usePageTitle('Курсы')
  const [search, setSearch] = useState('')
  const [lms, setLms] = useState('')
  const [sort, setSort] = useState('code')
  const [page, setPage] = useState(1)
  const [modal, setModal] = useState<{ course?: Course } | null>(null)
  const s = useDebounced(search)
  const qc = useQueryClient()
  const toast = useToast()
  const confirm = useConfirm()
  useEffect(() => setPage(1), [s, lms, sort])
  const q = useQuery({ queryKey: ['courses', s, lms, sort, page], queryFn: () => Courses.list({ search: s, lms, sort, page, size: 8 }), placeholderData: keepPreviousData })

  const remove = (c: Course) => confirm({
    title: `Удалить курс ${c.code}?`, ok: 'Удалить курс',
    text: `Будут удалены записи о ${c.stats.n} студентах на курсе, их активность, прогнозы и заметки. Действие необратимо.`,
    action: async () => { await Courses.remove(c.id); await qc.invalidateQueries({ queryKey: ['courses'] }); toast('Курс удалён') },
  })

  return (
    <>
      <div className="card">
        <div className="tools">
          <input className="grow" type="search" placeholder="Поиск по коду или названию" aria-label="Поиск курсов" value={search} onChange={(e) => setSearch(e.target.value)} />
          <select aria-label="Фильтр по LMS" value={lms} onChange={(e) => setLms(e.target.value)}>
            <option value="">Все LMS</option><option>Moodle</option><option>Canvas</option>
          </select>
          <select aria-label="Сортировка" value={sort} onChange={(e) => setSort(e.target.value)}>
            <option value="code">По коду</option><option value="title">По названию</option><option value="-created">Сначала новые</option>
          </select>
          <button className="btn pri" onClick={() => setModal({})}>+ Новый курс</button>
        </div>
      </div>
      <QueryView q={q}>
        {(d) => d.items.length === 0 ? (
          <Empty title="Курсы не найдены">{search || lms ? <><br />Измените поиск или фильтр</> : <><br />Создайте первый курс</>}</Empty>
        ) : (
          <div className="card">
            <table className="t stack">
              <thead><tr><th>Код</th><th>Название</th><th>LMS</th><th>Семестр</th><th>Преподаватель</th><th className="n">Студенты</th><th>Высокий риск</th><th><span className="sr">Действия</span></th></tr></thead>
              <tbody>
                {d.items.map((c) => (
                  <tr key={c.id}>
                    <td data-label="Код"><b>{c.code}</b></td>
                    <td data-label="Название"><Link className="link" to={`/courses/${c.id}`}>{c.title}</Link></td>
                    <td data-label="LMS">{c.lms}</td>
                    <td data-label="Семестр">{c.term}</td>
                    <td data-label="Преподаватель">{c.teacher_name}</td>
                    <td data-label="Студенты" className="n">{c.stats.n}</td>
                    <td data-label="Высокий риск">{c.stats.high ? <span className="bdg high">{c.stats.high}</span> : <span className="mute small">нет</span>}</td>
                    <td className="acts">
                      <button className="btn sm" onClick={() => setModal({ course: c })}>Изменить</button>{' '}
                      <button className="btn sm danger" onClick={() => remove(c)}>Удалить</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <Pager {...d} onPage={setPage} />
          </div>
        )}
      </QueryView>
      {modal && <CourseModal course={modal.course} onClose={() => setModal(null)} />}
    </>
  )
}
