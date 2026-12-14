import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { Link, useNavigate } from 'react-router-dom'
import type { z } from 'zod'
import { HOME, useAuth } from '../auth/AuthContext'
import { useToast } from '../components/feedback'
import { applyServerErrors, Field, FormError } from '../components/ui'
import { loginSchema, registerSchema } from '../lib/validation'

const BARS = [62, 70, 66, 58, 46, 40, 28, 18, 10, 6]

function HeroPicture() {
  return (
    <svg viewBox="0 0 540 290" role="img" aria-label="Пример: клики студента в LMS падают по неделям, а риск растёт">
      <rect x="14" y="20" width="510" height="258" rx="22" fill="#0c0e0d" opacity=".1" />
      <rect x="8" y="12" width="510" height="258" rx="22" fill="#fff" />
      <text x="34" y="50" fontFamily="Inter,sans-serif" fontSize="15" fill="#59625d">Клики в LMS по неделям</text>
      {BARS.map((h, i) => (
        <rect key={i} x={40 + i * 34} y={238 - h * 2.2} width="22" height={h * 2.2} rx="5" fill={i > 5 ? '#bb2129' : i > 3 ? '#d58a1c' : '#0c0e0d'} />
      ))}
      <line x1="34" x2="378" y1="152" y2="152" stroke="#59625d" strokeDasharray="5 5" />
      <text x="40" y="258" fontFamily="Inter,sans-serif" fontSize="13" fill="#59625d">Нед. 1</text>
      <text x="368" y="258" fontFamily="Inter,sans-serif" fontSize="13" fill="#59625d" textAnchor="end">Нед. 10</text>
      <g transform="translate(398 74)">
        <rect width="100" height="124" rx="16" fill="#fde1e2" />
        <text x="50" y="34" textAnchor="middle" fontFamily="Inter,sans-serif" fontSize="14" fill="#bb2129">риск</text>
        <text x="50" y="84" textAnchor="middle" fontFamily="Space Grotesk,sans-serif" fontWeight="700" fontSize="34" fill="#bb2129">↑</text>
        <text x="50" y="106" textAnchor="middle" fontFamily="Inter,sans-serif" fontSize="13" fill="#bb2129">растёт</text>
      </g>
    </svg>
  )
}

function LoginForm() {
  const { login } = useAuth()
  const nav = useNavigate()
  const toast = useToast()
  const [formErr, setFormErr] = useState('')
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<z.infer<typeof loginSchema>>({ resolver: zodResolver(loginSchema) })
  const onSubmit = handleSubmit(async (d) => {
    setFormErr('')
    try {
      const u = await login(d.email, d.password)
      toast(`Добро пожаловать, ${u.full_name}`)
      nav(HOME[u.role])
    } catch (e) {
      setFormErr(applyServerErrors(e, setError, ['email', 'password']))
    }
  })
  return (
    <form onSubmit={onSubmit} noValidate>
      <FormError message={formErr} />
      <Field label="Email" error={errors.email?.message}><input type="email" autoComplete="username" {...register('email')} /></Field>
      <Field label="Пароль" error={errors.password?.message}><input type="password" autoComplete="current-password" {...register('password')} /></Field>
      <button className="btn pri" type="submit" disabled={isSubmitting} style={{ width: '100%' }}>{isSubmitting ? 'Вход…' : 'Войти'}</button>
    </form>
  )
}

function RegisterForm() {
  const { register: signUp } = useAuth()
  const nav = useNavigate()
  const toast = useToast()
  const [formErr, setFormErr] = useState('')
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<z.infer<typeof registerSchema>>({ resolver: zodResolver(registerSchema) })
  const onSubmit = handleSubmit(async (d) => {
    setFormErr('')
    try {
      await signUp(d.full_name, d.email, d.password)
      toast('Аккаунт создан')
      nav('/me')
    } catch (e) {
      setFormErr(applyServerErrors(e, setError, ['full_name', 'email', 'password']))
    }
  })
  return (
    <form onSubmit={onSubmit} noValidate>
      <FormError message={formErr} />
      <Field label="Имя и фамилия" error={errors.full_name?.message}><input autoComplete="name" {...register('full_name')} /></Field>
      <Field label="Email" error={errors.email?.message}><input type="email" autoComplete="email" {...register('email')} /></Field>
      <Field label="Пароль" error={errors.password?.message}><input type="password" autoComplete="new-password" {...register('password')} /></Field>
      <Field label="Повторите пароль" error={errors.password2?.message}><input type="password" autoComplete="new-password" {...register('password2')} /></Field>
      <button className="btn pri" type="submit" disabled={isSubmitting} style={{ width: '100%' }}>{isSubmitting ? 'Создание…' : 'Создать аккаунт'}</button>
      <p className="mute small">Самостоятельно регистрируются только студенты. Преподавателей создаёт администратор.</p>
    </form>
  )
}

export function AuthPage() {
  const [mode, setMode] = useState<'login' | 'register'>('login')
  return (
    <div className="auth">
      <section className="hero">
        <Link to="/login" className="brand" aria-label="EduPredict — на главную"><i />EduPredict</Link>
        <div>
          <h1>Узнайте, кому нужна помощь, до экзамена</h1>
          <p>Система анализирует активность студентов в Moodle и Canvas — входы, клики, сдачу заданий и оценки — и прогнозирует риск не сдать курс.</p>
          <ul className="perks">
            <li>Импорт из Moodle и Canvas</li>
            <li>Прогноз риска по 11 признакам</li>
            <li>Причины и рекомендации</li>
          </ul>
        </div>
        <HeroPicture />
      </section>
      <main className="pane">
        <h2>{mode === 'login' ? 'Вход в систему' : 'Регистрация студента'}</h2>
        <div className="tabs" role="tablist">
          <button role="tab" aria-selected={mode === 'login'} onClick={() => setMode('login')}>Вход</button>
          <button role="tab" aria-selected={mode === 'register'} onClick={() => setMode('register')}>Регистрация</button>
        </div>
        {mode === 'login' ? <LoginForm /> : <RegisterForm />}
      </main>
    </div>
  )
}
