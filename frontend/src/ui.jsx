import { createContext, useCallback, useContext, useState } from 'react'
import { AlertTriangle, CheckCircle2, Info } from 'lucide-react'

export function Field({ label, hint, children }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
      {hint && <span className="hint">{hint}</span>}
    </label>
  )
}

export function NumberInput({ value, onChange, suffix, step = 'any', min = 0, max, ...rest }) {
  const el = (
    <input className="input" type="number" inputMode="decimal" step={step} min={min} max={max}
      value={value} onChange={(e) => onChange(e.target.value === '' ? '' : Number(e.target.value))} {...rest} />
  )
  return suffix ? <div className="input-suffix">{el}<span>{suffix}</span></div> : el
}

export function PageHead({ title, children }) {
  return (
    <header className="page-head">
      <h1>{title}</h1>
      {children && <p>{children}</p>}
    </header>
  )
}

const ICON = { bad: AlertTriangle, warn: AlertTriangle, ok: CheckCircle2, info: Info }
export function Alert({ kind = 'info', children }) {
  const I = ICON[kind]
  return <div className={`alert ${kind}`} role={kind === 'bad' ? 'alert' : 'status'}><I size={18} style={{ flex: 'none', marginTop: 2 }} /><div>{children}</div></div>
}

export function Empty({ title, children }) {
  return <div className="empty"><h3>{title}</h3><p>{children}</p></div>
}

const ToastCtx = createContext(() => {})
export const useToast = () => useContext(ToastCtx)

export function ToastProvider({ children }) {
  const [items, setItems] = useState([])
  const push = useCallback((text, kind = 'ok') => {
    const id = Math.random()
    setItems((x) => [...x, { id, text, kind }])
    setTimeout(() => setItems((x) => x.filter((i) => i.id !== id)), 3200)
  }, [])
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="toasts" aria-live="polite">
        {items.map((t) => <div key={t.id} className={`toast ${t.kind === 'bad' ? 'bad' : ''}`}>{t.text}</div>)}
      </div>
    </ToastCtx.Provider>
  )
}

export const STATUS = {
  green: { cls: 'ok', label: 'Lợi nhuận an toàn' },
  yellow: { cls: 'warn', label: 'Biên mỏng' },
  red: { cls: 'bad', label: 'Đang lỗ' },
}

export function copyText(text, toast) {
  navigator.clipboard.writeText(text).then(() => toast('Đã sao chép'), () => toast('Không sao chép được', 'bad'))
}
