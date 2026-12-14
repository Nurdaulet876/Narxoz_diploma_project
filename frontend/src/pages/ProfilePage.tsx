import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import type { z } from 'zod'
import { Auth } from '../api/endpoints'
import { useAuth } from '../auth/AuthContext'
import { useToast } from '../components/feedback'
import { usePageTitle } from '../components/Layout'
import { applyServerErrors, Field, FormError } from '../components/ui'
import { ROLE } from '../lib/format'
import { passwordSchema, profileSchema } from '../lib/validation'

export function ProfilePage() {
  usePageTitle('Профиль')
  const { user, setUser } = useAuth()
  const toast = useToast()
  const [e1, setE1] = useState('')
  const [e2, setE2] = useState('')
  const f1 = useForm<z.infer<typeof profileSchema>>({ resolver: zodResolver(profileSchema), defaultValues: { full_name: user?.full_name } })
  const f2 = useForm<z.infer<typeof passwordSchema>>({ resolver: zodResolver(passwordSchema) })
  if (!user) return null

  const saveName = f1.handleSubmit(async (d) => {
    setE1('')
    try { setUser(await Auth.updateMe(d.full_name)); toast('Имя обновлено') } catch (e) { setE1(applyServerErrors(e, f1.setError, ['full_name'])) }
  })
  const savePw = f2.handleSubmit(async (d) => {
    setE2('')
    try { await Auth.changePassword(d.old_password, d.new_password); f2.reset(); toast('Пароль изменён') } catch (e) { setE2(applyServerErrors(e, f2.setError, ['old_password', 'new_password'])) }
  })

  return (
    <div className="g2">
      <form className="card" onSubmit={saveName} noValidate>
        <h2>Личные данные</h2>
        <FormError message={e1} />
        <Field label="Имя и фамилия" error={f1.formState.errors.full_name?.message}><input autoComplete="name" {...f1.register('full_name')} /></Field>
        <p className="small" style={{ margin: '0 0 14px' }}>Email: <b>{user.email}</b> · роль: {ROLE[user.role]}<br /><span className="mute">Email и роль меняет администратор.</span></p>
        <button className="btn pri" type="submit" disabled={f1.formState.isSubmitting}>Сохранить</button>
      </form>
      <form className="card" onSubmit={savePw} noValidate>
        <h2>Смена пароля</h2>
        <FormError message={e2} />
        <Field label="Текущий пароль" error={f2.formState.errors.old_password?.message}><input type="password" autoComplete="current-password" {...f2.register('old_password')} /></Field>
        <Field label="Новый пароль" error={f2.formState.errors.new_password?.message}><input type="password" autoComplete="new-password" {...f2.register('new_password')} /></Field>
        <Field label="Повторите новый пароль" error={f2.formState.errors.new_password2?.message}><input type="password" autoComplete="new-password" {...f2.register('new_password2')} /></Field>
        <p className="mute small" style={{ marginTop: 0 }}>Пароль хранится на сервере только в виде хеша bcrypt.</p>
        <button className="btn pri" type="submit" disabled={f2.formState.isSubmitting}>Сменить пароль</button>
      </form>
    </div>
  )
}
