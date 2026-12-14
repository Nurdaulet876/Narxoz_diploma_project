import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { errorText } from '../api/client'
import { Admin } from '../api/endpoints'
import type { ModelMetrics } from '../api/types'
import { LineChart } from '../components/charts'
import { useToast } from '../components/feedback'
import { usePageTitle } from '../components/Layout'
import { Empty, QueryView, Tile } from '../components/ui'
import { featureLabel, fmtDate, pct1 } from '../lib/format'

function Metrics({ m }: { m: ModelMetrics }) {
  const cm = m.confusion_matrix
  const imp = m.feature_importances ? Object.entries(m.feature_importances).sort((a, b) => b[1] - a[1]) : []
  const maxImp = Math.max(0.0001, ...imp.map(([, v]) => v))
  const weeks = m.accuracy_by_week ? Object.entries(m.accuracy_by_week).sort((a, b) => Number(a[0]) - Number(b[0])) : []
  return (
    <>
      <div className="tiles">
        <Tile label="Accuracy" value={pct1(m.accuracy)} accent />
        <Tile label="F1" value={pct1(m.f1)} />
        <Tile label="Recall (риск)" value={pct1(m.recall)} />
        <Tile label="Precision (риск)" value={pct1(m.precision)} />
        <Tile label="ROC AUC" value={m.roc_auc?.toFixed(2) ?? '—'} />
      </div>
      <p className="mute small" style={{ margin: '10px 0 0' }}>Обучающая выборка: {m.n_train ?? '—'} · тестовая: {m.n_test ?? '—'}. Метрики посчитаны скриптом обучения на тестовой выборке.</p>
      <div className="g2" style={{ marginTop: 22 }}>
        <div className="card">
          <h2>Матрица ошибок</h2>
          {cm ? (
            <>
              <table className="t">
                <thead><tr><th>Факт \ Прогноз</th><th className="n">Сдаст</th><th className="n">Риск</th></tr></thead>
                <tbody>
                  <tr><td>Pass / Distinction</td><td className="n"><b>{cm[0][0]}</b></td><td className="n">{cm[0][1]}</td></tr>
                  <tr><td>Fail / Withdrawn</td><td className="n">{cm[1][0]}</td><td className="n"><b>{cm[1][1]}</b></td></tr>
                </tbody>
              </table>
              <p className="mute small">Пропущено студентов в риске: {cm[1][0]}. Для раннего предупреждения важнее высокий recall, чем precision.</p>
            </>
          ) : <Empty title="Нет данных" />}
        </div>
        <div className="card">
          <h2>Важность признаков</h2>
          {imp.length ? imp.map(([k, v]) => (
            <div className="imp" key={k}><span>{featureLabel(k)}</span><div className="meter"><i style={{ width: `${(v / maxImp) * 100}%` }} /></div><span className="mute small" style={{ textAlign: 'right' }}>{v.toFixed(3)}</span></div>
          )) : <Empty title="Модель не сообщила важность признаков"><br />Есть у деревьев решений и бустинга (feature_importances_)</Empty>}
        </div>
      </div>
      {weeks.length > 1 && (
        <div className="card" style={{ marginTop: 22 }}>
          <h2>Точность в зависимости от недели курса</h2>
          <LineChart label="Точность модели по неделям курса" labels={weeks.map(([w]) => `Н${w}`)} series={[{ values: weeks.map(([, v]) => Math.round(v * 1000) / 10), cls: 'acc' }]} yMax={100} unit="%" />
          <div className="legend"><span><i className="acc" />Accuracy, если прогнозировать на этой неделе</span></div>
        </div>
      )}
    </>
  )
}

export function ModelPage() {
  usePageTitle('Модель прогнозирования')
  const q = useQuery({ queryKey: ['model'], queryFn: Admin.model })
  const qc = useQueryClient()
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  const reload = async () => {
    setBusy(true)
    try {
      const r = await Admin.reloadModel()
      toast(`Модель ${r.version} загружена. Пересчитано прогнозов: ${r.predictions_updated}`)
      qc.invalidateQueries()
    } catch (e) { toast(errorText(e), true) } finally { setBusy(false) }
  }
  return (
    <QueryView q={q}>
      {(m) => (
        <>
          <div className="card">
            <div className="row sp" style={{ alignItems: 'flex-start' }}>
              <div>
                <h2 style={{ margin: 0 }}>{m.ready && m.meta ? `Модель ${m.meta.version} · ${m.meta.algorithm}` : 'Модель не загружена'}</h2>
                <p className="mute" style={{ margin: '6px 0 0' }}>
                  {m.ready && m.meta ? <>Обучена {m.meta.trained_at ? fmtDate(m.meta.trained_at) : '—'} на {m.meta.dataset ?? '—'} · цель: {m.meta.target ?? '—'}</> : m.message}
                </p>
              </div>
              <button className="btn pri" onClick={reload} disabled={busy || !m.ready}>{busy ? 'Загрузка…' : 'Загрузить модель и пересчитать прогнозы'}</button>
            </div>
            {!m.ready && (
              <ol className="howl" style={{ marginTop: 16 }}>
                <li>Скачайте OULAD и реализуйте шаги TODO в <code>backend/ml_training/train.py</code> (контракт — <code>ml_training/CONTRACT.md</code>).</li>
                <li>Запустите обучение: <code>python -m ml_training.train --data ../oulad --out model_artifacts</code>.</li>
                <li>Проверьте файлы: <code>python -m app.ml.check</code>, затем обновите эту страницу и нажмите кнопку выше.</li>
              </ol>
            )}
          </div>
          {m.ready && m.meta?.metrics && <Metrics m={m.meta.metrics} />}
          <div className="card">
            <h2>Признаки, которые получает модель</h2>
            <p className="small mute" style={{ marginTop: 0 }}>Считаются функцией <code>compute_features()</code> в <code>backend/app/ml/features.py</code> — одинаково при обучении и на сайте.</p>
            <ol className="howl">{m.feature_names.map((f) => <li key={f}><code>{f}</code> — {featureLabel(f)}</li>)}</ol>
          </div>
          <div className="card">
            <h2>История версий</h2>
            {m.versions.length === 0 ? <Empty title="Модель ещё не загружалась" /> : (
              <table className="t stack">
                <thead><tr><th>Версия</th><th>Алгоритм</th><th>Загружена</th><th className="n">Accuracy</th><th className="n">F1</th><th className="n">Recall</th><th>Статус</th></tr></thead>
                <tbody>
                  {m.versions.map((v) => (
                    <tr key={v.id}>
                      <td data-label="Версия"><b>{v.version}</b></td>
                      <td data-label="Алгоритм">{v.algorithm}</td>
                      <td data-label="Загружена">{fmtDate(v.loaded_at)}</td>
                      <td data-label="Accuracy" className="n">{pct1(v.metrics.accuracy)}</td>
                      <td data-label="F1" className="n">{pct1(v.metrics.f1)}</td>
                      <td data-label="Recall" className="n">{pct1(v.metrics.recall)}</td>
                      <td data-label="Статус">{v.is_active ? <span className="bdg low">Активна</span> : <span className="bdg none">Архив</span>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </>
      )}
    </QueryView>
  )
}
