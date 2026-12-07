import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../auth'
import { Alert, Field } from '../ui'

export default function Auth() {
  const { signIn, signUp } = useAuth()
  const nav = useNavigate()
  const [mode, setMode] = useState('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setError(''); setBusy(true)
    try {
      await (mode === 'login' ? signIn : signUp)(email.trim(), password)
      nav('/', { replace: true })
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const isLogin = mode === 'login'
  return (
    <div className="auth">
      <section className="auth-aside">
        <div className="brand" style={{ padding: 0 }}><span className="brand-mark">L</span>Launchpad</div>
        <div>
          <h1>Biết mình lời bao nhiêu trước khi đăng sản phẩm đầu tiên.</h1>
          <p>Công cụ cho nhà bán hàng mới trên Shopee: viết tên sản phẩm đúng chuẩn, tính giá sau khi trừ đủ các loại phí sàn, và gợi ý combo từ đơn hàng thật.</p>
          <div className="sample" aria-hidden="true">
            <div className="flow-bar">
              <div className="flow-seg cost" style={{ flex: 50 }} />
              <div className="flow-seg ship" style={{ flex: 6 }} />
              <div className="flow-seg fee" style={{ flex: 13 }} />
              <div className="flow-seg svc" style={{ flex: 7 }} />
              <div className="flow-seg fixed" style={{ flex: 3 }} />
              <div className="flow-seg profit" style={{ flex: 12 }} />
            </div>
            <small>Mỗi đồng giá bán được chia cho giá vốn, ship, phí sàn và lợi nhuận.</small>
          </div>
        </div>
        <small style={{ color: '#7f8da3' }}>Đồ án tốt nghiệp. Mức phí và từ khóa trong hệ thống là dữ liệu cấu hình, cần đối chiếu chính sách Shopee hiện hành.</small>
      </section>

      <section className="auth-main">
        <form className="auth-card stack" onSubmit={submit}>
          <div>
            <h1 style={{ fontSize: '1.45rem' }}>{isLogin ? 'Đăng nhập' : 'Tạo tài khoản'}</h1>
            <p className="muted-2" style={{ marginTop: 4 }}>
              {isLogin ? 'Chào mừng bạn quay lại.' : 'Mất chưa tới một phút, sau đó bạn thiết lập shop của mình.'}
            </p>
          </div>
          {error && <Alert kind="bad">{error}</Alert>}
          <Field label="Email">
            <input className="input" type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
          </Field>
          <Field label="Mật khẩu" hint={isLogin ? undefined : 'Tối thiểu 6 ký tự'}>
            <input className="input" type="password" required minLength={isLogin ? undefined : 6}
              autoComplete={isLogin ? 'current-password' : 'new-password'} value={password} onChange={(e) => setPassword(e.target.value)} />
          </Field>
          <button className="btn block" disabled={busy}>{busy ? 'Đang xử lý…' : isLogin ? 'Đăng nhập' : 'Tạo tài khoản'}</button>
          <p className="muted-2" style={{ textAlign: 'center', fontSize: '.9rem' }}>
            {isLogin ? 'Chưa có tài khoản? ' : 'Đã có tài khoản? '}
            <a href="#" onClick={(e) => { e.preventDefault(); setMode(isLogin ? 'register' : 'login'); setError('') }}>
              {isLogin ? 'Đăng ký' : 'Đăng nhập'}
            </a>
          </p>
        </form>
      </section>
    </div>
  )
}
