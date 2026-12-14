import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import { Dash } from '../api/endpoints'
import type { Notification } from '../api/types'
import { usePageTitle } from '../components/Layout'
import { useToast } from '../components/feedback'
import { DistBar, Empty, ModelNotReady, QueryView, RiskCell, Tile } from '../components/ui'
import { fmtDateTime } from '../lib/format'

function NotificationItem({ n }: { n: Notification }) {
  const nav = useNavigate()
  const qc = useQueryClient()
  const open = async () => {
    await Dash.read(n.id).catch(() => {})
    qc.invalidateQueries({ queryKey: ['notifications'] })
    if (n.enrollment_id) nav(`/enrollments/${n.enrollment_id}`)
  }
  return (
    <li className={n.is_read ? '' : 'unread'}>
      <button className="link" onClick={open}>{n.text}</button>
      <div className="mute small">{fmtDateTime(n.created_at)}</div>
    </li>
  )
}

export function TeacherDashboardPage() {
  usePageTitle('Обзор')
  const q = useQuery({ queryKey: ['dashboard', 'teacher'], queryFn: Dash.teacher })
  return (
    <QueryView q={q}>
      {(d) => (
        <>
          {!d.model_ready && <ModelNotReady />}
          <div className="tiles">
            <Tile label="Высокий риск" value={d.stats.high} sub={`из ${d.total} студентов`} accent />
            <Tile label="Средний риск" value={d.stats.medium} sub="нужен присмотр" />
            <Tile label="Низкий риск" value={d.stats.low} sub="идут в темпе" />
            <Tile label="Средний балл" value={d.avg_score ?? '—'} sub="по всем курсам" />
          </div>
          <div className="g2">
            <div className="card">
              <h2>Требуют внимания</h2>
              {d.attention.length ? (
                <table className="t stack">
                  <thead><tr><th>Студент</th><th>Курс</th><th>Риск</th></tr></thead>
                  <tbody>
                    {d.attention.map((r) => (
                      <tr key={r.enrollment_id}>
                        <td data-label="Студент"><Link className="link" to={`/enrollments/${r.enrollment_id}`}>{r.full_name}</Link></td>
                        <td data-label="Курс">{r.course_code}</td>
                        <td data-label="Риск"><RiskCell p={r.probability} level={r.risk_level} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : <Empty title={d.model_ready ? 'Все студенты в зоне низкого риска' : 'Прогнозов пока нет'} />}
            </div>
            <div className="card">
              <h2>Мои курсы</h2>
              {d.courses.length ? d.courses.map((c) => (
                <div className="crow" key={c.id}>
                  <div className="row sp"><Link className="link" to={`/courses/${c.id}`}>{c.code} · {c.title}</Link><span className="mute small">{c.stats.n} студ.</span></div>
                  <DistBar stats={c.stats} />
                </div>
              )) : <Empty title="Курсов пока нет"><div style={{ marginTop: 12 }}><Link className="btn pri" to="/courses">Создать курс</Link></div></Empty>}
            </div>
          </div>
          <div className="card">
            <div className="row sp" style={{ marginBottom: 6 }}><h2 style={{ margin: 0 }}>Последние уведомления</h2><Link className="link" to="/notifications">Все уведомления</Link></div>
            {d.notifications.length ? <ul className="nl">{d.notifications.map((n) => <NotificationItem key={n.id} n={n} />)}</ul> : <Empty title="Новых уведомлений нет" />}
          </div>
        </>
      )}
    </QueryView>
  )
}

export function NotificationsPage() {
  usePageTitle('Уведомления')
  const qc = useQueryClient()
  const toast = useToast()
  const q = useQuery({ queryKey: ['notifications'], queryFn: Dash.notifications })
  const readAll = useMutation({
    mutationFn: Dash.readAll,
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['notifications'] }); qc.invalidateQueries({ queryKey: ['unread'] }); toast('Все уведомления прочитаны') },
    onError: (e: Error) => toast(e.message, true),
  })
  return (
    <QueryView q={q}>
      {(list) => (
        <div className="card">
          <div className="row sp" style={{ marginBottom: 6 }}>
            <h2 style={{ margin: 0 }}>Все уведомления</h2>
            {list.some((n) => !n.is_read) && <button className="btn" disabled={readAll.isPending} onClick={() => readAll.mutate()}>Отметить все прочитанными</button>}
          </div>
          {list.length ? <ul className="nl">{list.map((n) => <NotificationItem key={n.id} n={n} />)}</ul>
            : <Empty title="Уведомлений нет"><br />Здесь появятся студенты, перешедшие в зону высокого риска</Empty>}
        </div>
      )}
    </QueryView>
  )
}
