import { useEffect, useState } from 'react'
import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { errorText } from '../api/client'
import { Admin } from '../api/endpoints'
import type { UserAdmin } from '../api/types'
import { useAuth } from '../auth/AuthContext'
import { Modal, useConfirm, useToast } from '../components/feedback'
import { usePageTitle } from '../components/Layout'
import { applyServerErrors, Empty, Field, FormError, Pager, QueryView } from '../components/ui'
import { fmtDate, ROLE } from '../lib/format'
import { userSchema } from '../lib/validation'
import { useDebounced } from './CoursesPage'

type Form = { full_name: string; email: string; role: 'admin' | 'teacher' | 'student'; password?: string }

function UserModal({ user, onClose }: { user?: UserAdmin; onClose: () => void }) {
  const qc = useQueryClient()
  const toast = useToast()
  const [formErr, setFormErr] = useState('')
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<Form>({
    resolver: zodResolver(userSchema(!user)),
    defaultValues: { full_name: user?.full_name ?? '', email: user?.email ?? '', role: user?.role ?? 'student', password: '' },
  })
  const onSubmit = handleSubmit(async (d) => {
    setFormErr('')
    try {
      if (user) await Admin.updateUser(user.id, { full_name: d.full_name, email: d.email, role: d.role })
      else await Admin.createUser(d)
      await qc.invalidateQueries({ queryKey: ['users'] })
      toast(user ? 'Пользователь обновлён' : 'Пользователь создан')
      onClose()
    } catch (e) { setFormErr(applyServerErrors(e, setError, ['full_name', 'email', 'role', 'password'])) }
  })
  return (
    <Modal title={user ? 'Изменить пользователя' : 'Новый пользователь'} onClose={onClose}>
      <form onSubmit={onSubmit} noValidate>
        <FormError message={formErr} />
        <Field label="Имя и фамилия" error={errors.full_name?.message}><input {...register('full_name')} /></Field>
        <Field label="Email" error={errors.email?.message}><input type="email" {...register('email')} /></Field>
        <Field label="Роль" error={errors.role?.message}>
          <select {...register('role')}><option value="student">Студент</option><option value="teacher">Преподаватель</option><option value="admin">Администратор</option></select>
        </Field>
        {!user && <Field label="Временный пароль" error={errors.password?.message}><input type="password" autoComplete="new-password" {...register('password')} /></Field>}
        <div className="mact">
          <button type="button" className="btn" onClick={onClose}>Отмена</button>
          <button type="submit" className="btn pri" disabled={isSubmitting}>Сохранить</button>
        </div>
      </form>
    </Modal>
  )
}

export function UsersPage() {
  usePageTitle('Пользователи')
  const { user: me } = useAuth()
  const [search, setSearch] = useState('')
  const [role, setRole] = useState('')
  const [page, setPage] = useState(1)
  const [modal, setModal] = useState<{ user?: UserAdmin } | null>(null)
  const s = useDebounced(search)
  const qc = useQueryClient()
  const toast = useToast()
  const confirm = useConfirm()
  useEffect(() => setPage(1), [s, role])
  const q = useQuery({ queryKey: ['users', s, role, page], queryFn: () => Admin.users({ search: s, role, page }), placeholderData: keepPreviousData })
  const refresh = () => qc.invalidateQueries({ queryKey: ['users'] })

  const toggle = async (u: UserAdmin) => {
    try { const r = await Admin.toggleUser(u.id); refresh(); toast(r.is_active ? 'Пользователь разблокирован' : 'Пользователь заблокирован') }
    catch (e) { toast(errorText(e), true) }
  }

  return (
    <>
      <div className="card"><div className="tools">
        <input className="grow" type="search" placeholder="Поиск по имени или email" aria-label="Поиск пользователей" value={search} onChange={(e) => setSearch(e.target.value)} />
        <select aria-label="Фильтр по роли" value={role} onChange={(e) => setRole(e.target.value)}>
          <option value="">Все роли</option><option value="admin">Администраторы</option><option value="teacher">Преподаватели</option><option value="student">Студенты</option>
        </select>
        <button className="btn pri" onClick={() => setModal({})}>+ Пользователь</button>
      </div></div>
      <QueryView q={q}>
        {(d) => d.items.length === 0 ? <Empty title="Пользователи не найдены"><br />Измените поиск или фильтр роли</Empty> : (
          <div className="card">
            <table className="t stack">
              <thead><tr><th>Пользователь</th><th>Роль</th><th>Статус</th><th className="n">Курсы</th><th>Создан</th><th><span className="sr">Действия</span></th></tr></thead>
              <tbody>
                {d.items.map((u) => {
                  const self = u.id === me?.id
                  return (
                    <tr key={u.id}>
                      <td data-label="Пользователь"><b>{u.full_name}</b>{self && <span className="mute small"> (вы)</span>}<div className="mute small">{u.email}</div></td>
                      <td data-label="Роль">{ROLE[u.role]}</td>
                      <td data-label="Статус">{u.is_active ? <span className="bdg low">Активен</span> : <span className="bdg high">Заблокирован</span>}</td>
                      <td data-label="Курсы" className="n">{u.role === 'admin' ? '—' : u.links}</td>
                      <td data-label="Создан">{fmtDate(u.created_at)}</td>
                      <td className="acts">
                        <button className="btn sm" onClick={() => setModal({ user: u })}>Изменить</button>{' '}
                        <button className="btn sm" disabled={self} onClick={() => toggle(u)}>{u.is_active ? 'Блокировать' : 'Разблокировать'}</button>{' '}
                        <button className="btn sm danger" disabled={self} onClick={() => confirm({
                          title: `Удалить ${u.full_name}?`, ok: 'Удалить',
                          text: u.role === 'student' ? 'Записи студента на курсах, его активность и прогнозы будут удалены.' : 'Учётная запись будет удалена без возможности восстановления.',
                          action: async () => { await Admin.removeUser(u.id); refresh(); toast('Пользователь удалён') },
                        })}>Удалить</button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
            <Pager {...d} onPage={setPage} />
          </div>
        )}
      </QueryView>
      {modal && <UserModal user={modal.user} onClose={() => setModal(null)} />}
    </>
  )
}
