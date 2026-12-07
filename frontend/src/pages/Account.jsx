import { useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import { Alert, Field, PageHead, useToast } from '../ui'

const EMPTY = { current: '', next: '', again: '' }

export default function Account() {
  const { me } = useAuth()
  const toast = useToast()
  const [f, setF] = useState(EMPTY)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const min = me.role === 'admin' ? 12 : 8
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })

  async function submit(e) {
    e.preventDefault(); setError('')
    if (f.next !== f.again) return setError('Hai lần nhập mật khẩu mới chưa khớp nhau.')
    setBusy(true)
    try {
      const d = await api('/me/password', { method: 'PUT', body: { current_password: f.current, new_password: f.next } })
      localStorage.setItem('token', d.access_token)
      setF(EMPTY); toast('Đã đổi mật khẩu')
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  return (
    <>
      <PageHead title="Tài khoản">{me.email} · {me.role === 'admin' ? 'Quản trị viên' : 'Người bán'}</PageHead>
      <form className="panel stack" onSubmit={submit} style={{ maxWidth: 480 }}>
        <div>
          <h2>Đổi mật khẩu</h2>
          <p className="muted-2" style={{ marginTop: 4 }}>Sau khi đổi, các thiết bị khác đang đăng nhập tài khoản này sẽ phải đăng nhập lại.</p>
        </div>
        {error && <Alert kind="bad">{error}</Alert>}
        <Field label="Mật khẩu hiện tại"><input className="input" type="password" required autoComplete="current-password" value={f.current} onChange={set('current')} /></Field>
        <Field label="Mật khẩu mới" hint={`Ít nhất ${min} ký tự`}><input className="input" type="password" required minLength={min} maxLength={72} autoComplete="new-password" value={f.next} onChange={set('next')} /></Field>
        <Field label="Nhập lại mật khẩu mới"><input className="input" type="password" required minLength={min} maxLength={72} autoComplete="new-password" value={f.again} onChange={set('again')} /></Field>
        <div><button className="btn" disabled={busy}>Đổi mật khẩu</button></div>
      </form>
    </>
  )
}
