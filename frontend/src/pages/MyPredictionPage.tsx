import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Enrollments } from '../api/endpoints'
import { usePageTitle } from '../components/Layout'
import { ActivityChart, FactorsCard, PredictionCard, RecommendationsCard, WhatIf } from '../components/prediction'
import { Empty, QueryView } from '../components/ui'

export function MyPredictionPage() {
  usePageTitle('Мой прогноз')
  const q = useQuery({ queryKey: ['me', 'courses'], queryFn: Enrollments.mine })
  return (
    <QueryView q={q}>
      {(list) => list.length === 0 ? (
        <Empty title="Вы пока не записаны ни на один курс"><br />Обратитесь к преподавателю, чтобы он добавил вас на курс</Empty>
      ) : (
        <>
          <p className="mute" style={{ margin: 0 }}>Прогноз рассчитан по вашей активности в LMS. Это подсказка, а не оценка: всё ещё можно изменить.</p>
          {list.map((d) => (
            <section className="grp" key={d.enrollment_id}>
              <h2 className="sec">{d.course.code} · {d.course.title}</h2>
              <div className="g2">
                <PredictionCard p={d.prediction} modelReady={Boolean(d.prediction)} />
                <RecommendationsCard p={d.prediction} />
              </div>
              <div className="g2">
                <div className="card"><h2>Моя активность и среднее по курсу</h2><ActivityChart activities={d.activities} avg={d.weekly_avg_clicks} who="Вы" /></div>
                <FactorsCard p={d.prediction} student />
              </div>
              {d.prediction && <WhatIf enrollmentId={d.enrollment_id} missed={d.features?.missed_count ?? 0} />}
              <div><Link className="btn" to={`/enrollments/${d.enrollment_id}`}>Подробнее: оценки и активность по неделям</Link></div>
            </section>
          ))}
        </>
      )}
    </QueryView>
  )
}
