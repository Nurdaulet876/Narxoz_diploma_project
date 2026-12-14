import { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { Dash } from '../api/endpoints'
import { HOME, useAuth } from '../auth/AuthContext'
import { ROLE } from '../lib/format'
import { useToast } from './feedback'

const NAV = {
  teacher: [['/dashboard', 'Обзор'], ['/courses', 'Курсы'], ['/notifications', 'Уведомления'], ['/profile', 'Профиль']],
  student: [['/me', 'Мой прогноз'], ['/profile', 'Профиль']],
  admin: [['/admin', 'Обзор'], ['/admin/users', 'Пользователи'], ['/courses', 'Курсы'], ['/admin/model', 'Модель'],
    ['/admin/imports', 'Импорты'], ['/admin/audit', 'Журнал действий'], ['/profile', 'Профиль']],
} as const

export function useTheme() {
  const [theme, setTheme] = useState<'light' | 'dark'>(() => {
    try { return (localStorage.getItem('edupredict.theme') as 'light' | 'dark') || 'light' } catch { return 'light' }
  })
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    try { localStorage.setItem('edupredict.theme', theme) } catch { /* ignore */ }
  }, [theme])
  return { theme, toggle: () => setTheme((t) => (t === 'light' ? 'dark' : 'light')) }
}

/** Заголовок страницы в шапке и во вкладке браузера. */
export function usePageTitle(title: string) {
  useEffect(() => {
    document.title = `${title} · EduPredict`
    const h = document.getElementById('page-title')
    if (h) h.textContent = title
  }, [title])
}

export function Layout() {
  const { user, logout } = useAuth()
  const { theme, toggle } = useTheme()
  const toast = useToast()
  const nav = useNavigate()
  const loc = useLocation()
  const unread = useQuery({ queryKey: ['unread', loc.pathname], queryFn: Dash.unread, enabled: user?.role === 'teacher' })
  useEffect(() => { document.getElementById('main')?.focus({ preventScroll: true }) }, [loc.pathname])
  if (!user) return null

  return (
    <div className="app">
      <aside className="side">
        <Link to={HOME[user.role]} className="brand" aria-label="EduPredict — на главную"><i />EduPredict</Link>
        <nav aria-label="Основное меню">
          {NAV[user.role].map(([to, label]) => (
            <NavLink key={to} to={to} end={to === '/admin'}>
              {label}
              {to === '/notifications' && !!unread.data?.count && <span className="cnt" aria-label={`непрочитанных: ${unread.data.count}`}>{unread.data.count}</span>}
            </NavLink>
          ))}
        </nav>
        <div className="who">
          <span><b>{user.full_name}</b>{ROLE[user.role]}</span>
          <div className="row">
            <button className="btn sm" onClick={toggle} aria-label="Переключить тему">{theme === 'light' ? 'Тёмная тема' : 'Светлая тема'}</button>
            <button className="btn sm" onClick={async () => { await logout(); toast('Вы вышли из системы'); nav('/login') }}>Выйти</button>
          </div>
        </div>
      </aside>
      <div>
        <header className="top"><h1 id="page-title">EduPredict</h1></header>
        <main id="main" tabIndex={-1}><Outlet /></main>
      </div>
    </div>
  )
}
