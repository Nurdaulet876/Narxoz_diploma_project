import { useEffect, useState } from 'react'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Admin, Dash } from '../api/endpoints'
import type { AuditRow } from '../api/types'
import { usePageTitle } from '../components/Layout'
import { DistBar, Empty, ModelNotReady, Pager, QueryView, Tile } from '../components/ui'
import { fmtDateTime } from '../lib/format'
import { useDebounced } from './CoursesPage'

const AuditTable = ({ rows }: { rows: AuditRow[] }) => (
  <table className="t stack">
    <thead><tr><th>Время</th><th>Пользователь</th><th>Действие</th><th>Детали</th></tr></thead>
    <tbody>
      {rows.map((a) => (
        <tr key={a.id}>
          <td data-label="Время" style={{ whiteSpace: 'nowrap' }}>{fmtDateTime(a.created_at)}</td>
          <td data-label="Пользователь">{a.user_name}</td>
          <td data-label="Действие">{a.action}</td>
          <td data-label="Детали" className="mute">{a.detail}</td>
        </tr>
      ))}
    </tbody>
  </table>
)

export function AdminDashboardPage() {
  usePageTitle('Обзор системы')
  const q = useQuery({ queryKey: ['dashboard', 'admin'], queryFn: Dash.admin })
  return (
    <QueryView q={q}>
      {(d) => (
        <>
          {!d.model_ready && <ModelNotReady admin />}
          <div className="tiles">
            <Tile label="Высокий риск" value={d.stats.high} sub={`из ${d.stats.n} записей студент–курс`} accent />
            <Tile label="Пользователи" value={d.users} sub={`${d.teachers} преп. · ${d.students} студ.`} />
            <Tile label="Курсы" value={d.courses} sub="во всех LMS" />
            <Tile label="Прогнозов" value={d.predictions} sub="в истории" />
            <Tile label="Заблокировано" value={d.blocked} sub="учётных записей" />
          </div>
          <div className="g2">
            <div className="card">
              <div className="row sp"><h2>Модель</h2><Link className="link" to="/admin/model">Подробнее</Link></div>
              <p style={{ margin: 0 }}>{d.model_ready ? <>Активна версия <b>{d.model_version ?? 'не зарегистрирована — нажмите «Загрузить модель»'}</b></> : 'Модель не загружена'}</p>
            </div>
            <div className="card"><h2>Риск по всей системе</h2><DistBar stats={d.stats} /></div>
          </div>
          <div className="card">
            <div className="row sp" style={{ marginBottom: 6 }}><h2 style={{ margin: 0 }}>Последние действия</h2><Link className="link" to="/admin/audit">Весь журнал</Link></div>
            <AuditTable rows={d.recent_audit} />
          </div>
        </>
      )}
    </QueryView>
  )
}

const STATUS: Record<string, [string, string]> = { success: ['Успешно', 'low'], partial: ['Частично', 'medium'], failed: ['Ошибка', 'high'] }

export function ImportsPage() {
  usePageTitle('Журнал импортов')
  const q = useQuery({ queryKey: ['imports'], queryFn: Admin.imports })
  return (
    <QueryView q={q}>
      {(list) => (
        <div className="card">
          {list.length === 0 ? <Empty title="Импортов пока не было" /> : (
            <table className="t stack">
              <thead><tr><th>Время</th><th>Курс</th><th>Файл</th><th>Загрузил</th><th className="n">Строк</th><th className="n">Ошибок</th><th>Статус</th></tr></thead>
              <tbody>
                {list.map((i) => (
                  <tr key={i.id}>
                    <td data-label="Время" style={{ whiteSpace: 'nowrap' }}>{fmtDateTime(i.created_at)}</td>
                    <td data-label="Курс">{i.course_code}</td>
                    <td data-label="Файл">{i.file_name}</td>
                    <td data-label="Загрузил">{i.user_name}</td>
                    <td data-label="Строк" className="n">{i.rows_ok}</td>
                    <td data-label="Ошибок" className="n">{i.rows_failed}</td>
                    <td data-label="Статус"><span className={`bdg ${STATUS[i.status]?.[1] ?? 'none'}`}>{STATUS[i.status]?.[0] ?? i.status}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </QueryView>
  )
}

export function AuditPage() {
  usePageTitle('Журнал действий')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const s = useDebounced(search)
  useEffect(() => setPage(1), [s])
  const q = useQuery({ queryKey: ['audit', s, page], queryFn: () => Admin.audit({ search: s, page }), placeholderData: keepPreviousData })
  return (
    <>
      <div className="card"><div className="tools">
        <input className="grow" type="search" placeholder="Поиск по пользователю, действию или деталям" aria-label="Поиск в журнале" value={search} onChange={(e) => setSearch(e.target.value)} />
      </div></div>
      <QueryView q={q}>
        {(d) => d.items.length === 0 ? <Empty title="Ничего не найдено" /> : (
          <div className="card"><AuditTable rows={d.items} /><Pager {...d} onPage={setPage} /></div>
        )}
      </QueryView>
    </>
  )
}
