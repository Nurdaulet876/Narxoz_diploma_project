import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react'

/* ---------- Уведомления (toast) ---------- */
type Toast = { id: number; text: string; bad?: boolean }
const ToastCtx = createContext<(text: string, bad?: boolean) => void>(() => {})

/* ---------- Модальное окно ---------- */
export function Modal({ title, onClose, children, wide }: { title: string; onClose: () => void; children: ReactNode; wide?: boolean }) {
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const prev = document.activeElement as HTMLElement | null
    const first = box.current?.querySelector<HTMLElement>('input:not([type=hidden]), select, textarea, button')
    first?.focus()
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    document.addEventListener('keydown', onKey)
    return () => { document.removeEventListener('keydown', onKey); prev?.focus?.() }
  }, [onClose])
  return (
    <div className="modal">
      <div className="mback" onClick={onClose} />
      <div className="mbox" role="dialog" aria-modal="true" aria-labelledby="modal-title" ref={box} style={wide ? { width: 'min(760px, 100%)' } : undefined}>
        <h2 id="modal-title">{title}</h2>
        {children}
      </div>
    </div>
  )
}

/* ---------- Подтверждение опасных действий ---------- */
type ConfirmOpts = { title: string; text: string; ok: string; action: () => Promise<unknown> }
const ConfirmCtx = createContext<(o: ConfirmOpts) => void>(() => {})

export function FeedbackProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([])
  const [confirm, setConfirm] = useState<ConfirmOpts | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')

  const toast = useCallback((text: string, bad = false) => {
    const id = Date.now() + Math.random()
    setToasts((t) => [...t, { id, text, bad }])
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 4200)
  }, [])

  const close = useCallback(() => { setConfirm(null); setErr('') }, [])

  const run = async () => {
    if (!confirm) return
    setBusy(true)
    setErr('')
    try {
      await confirm.action()
      setConfirm(null)
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Ошибка')
    } finally {
      setBusy(false)
    }
  }

  return (
    <ToastCtx.Provider value={toast}>
      <ConfirmCtx.Provider value={(o) => { setErr(''); setConfirm(o) }}>
        {children}
        {confirm && (
          <Modal title={confirm.title} onClose={close}>
            {err && <div className="ferr" role="alert">{err}</div>}
            <p>{confirm.text}</p>
            <div className="mact">
              <button className="btn" onClick={close}>Отмена</button>
              <button className="btn danger" onClick={run} disabled={busy}>{busy ? 'Подождите…' : confirm.ok}</button>
            </div>
          </Modal>
        )}
        <div className="toasts" aria-live="polite">
          {toasts.map((t) => <div key={t.id} className={`toast${t.bad ? ' bad' : ''}`}>{t.text}</div>)}
        </div>
      </ConfirmCtx.Provider>
    </ToastCtx.Provider>
  )
}

export const useToast = () => useContext(ToastCtx)
export const useConfirm = () => useContext(ConfirmCtx)
