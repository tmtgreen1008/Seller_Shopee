import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import { Alert, Field, useToast } from '../ui'

const LEVELS = [
  ['beginner', 'Mới hoàn toàn', 'Chưa từng bán trên Shopee'],
  ['some', 'Đã bán thử', 'Có vài đơn, còn bỡ ngỡ về phí'],
  ['experienced', 'Đã quen', 'Muốn công cụ để làm nhanh hơn'],
]

export default function Onboarding() {
  const { me, refresh } = useAuth()
  const nav = useNavigate()
  const toast = useToast()
  const [cats, setCats] = useState([])
  const [level, setLevel] = useState(me.experience_level in { beginner: 1, some: 1, experienced: 1 } ? me.experience_level : 'beginner')
  const [shop, setShop] = useState({
    name: me.shop?.name || '', category: me.shop?.category || '',
    freeship_xtra: me.shop?.freeship_xtra || false, voucher_xtra: me.shop?.voucher_xtra || false,
    uses_fbs: me.shop?.uses_fbs || false,
  })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const editing = me.onboarded

  useEffect(() => { api('/categories').then(setCats).catch(() => {}) }, [])

  async function submit(e) {
    e.preventDefault()
    if (!shop.category) return setError('Hãy chọn ngành hàng chính của shop.')
    setError(''); setBusy(true)
    try {
      await api('/me/onboarding', { method: 'PUT', body: { experience_level: level, shop } })
      await refresh()
      toast(editing ? 'Đã cập nhật shop' : 'Đã thiết lập shop')
      nav('/', { replace: true })
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="onboard">
      <div className="brand" style={{ color: 'var(--ink)', padding: '0 0 28px' }}><span className="brand-mark">L</span>Launchpad</div>
      <header className="page-head">
        <h1>{editing ? 'Thông tin shop' : 'Thiết lập shop của bạn'}</h1>
        <p>Các thông tin này giúp hệ thống chọn đúng mức phí và điền sẵn các biểu mẫu. Bạn có thể sửa lại bất cứ lúc nào.</p>
      </header>
      <form className="stack" onSubmit={submit} style={{ gap: 18 }}>
        {error && <Alert kind="bad">{error}</Alert>}
        <section className="panel stack">
          <h2>Bạn đã quen với Shopee tới đâu?</h2>
          <div className="choice" role="radiogroup">
            {LEVELS.map(([v, t, d]) => (
              <label key={v}>
                <input type="radio" name="level" checked={level === v} onChange={() => setLevel(v)} />
                <b>{t}</b><small className="muted">{d}</small>
              </label>
            ))}
          </div>
        </section>

        <section className="panel stack">
          <h2>Shop</h2>
          <div className="cols-2">
            <Field label="Tên shop">
              <input className="input" required value={shop.name} onChange={(e) => setShop({ ...shop, name: e.target.value })} />
            </Field>
            <Field label="Ngành hàng chính" hint="Quyết định mức phí cố định áp dụng">
              <select className="select" required value={shop.category} onChange={(e) => setShop({ ...shop, category: e.target.value })}>
                <option value="">Chọn ngành hàng</option>
                {cats.map((c) => <option key={c}>{c}</option>)}
              </select>
            </Field>
          </div>
          <div className="cols-2">
            <label className="check">
              <input type="checkbox" checked={shop.freeship_xtra} onChange={(e) => setShop({ ...shop, freeship_xtra: e.target.checked })} />
              <span>Freeship Xtra<small className="muted">Shop đã tham gia chương trình miễn phí vận chuyển</small></span>
            </label>
            <label className="check">
              <input type="checkbox" checked={shop.voucher_xtra} onChange={(e) => setShop({ ...shop, voucher_xtra: e.target.checked })} />
              <span>Voucher Xtra<small className="muted">Shop đã tham gia chương trình voucher của sàn</small></span>
            </label>
            <label className="check">
              <input type="checkbox" checked={shop.uses_fbs} onChange={(e) => setShop({ ...shop, uses_fbs: e.target.checked })} />
              <span>Gửi kho FBS<small className="muted">Shop gửi hàng vào kho Shopee, hoặc đang cân nhắc</small></span>
            </label>
          </div>
        </section>
        <div className="row">
          <button className="btn" disabled={busy}>{busy ? 'Đang lưu…' : editing ? 'Lưu thay đổi' : 'Bắt đầu'}</button>
          {editing && <button type="button" className="btn ghost" onClick={() => nav(-1)}>Hủy</button>}
        </div>
      </form>
    </div>
  )
}
