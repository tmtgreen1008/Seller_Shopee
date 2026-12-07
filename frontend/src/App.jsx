import { useState } from 'react'
import Bundling from './Bundling'
import Listing from './Listing'
import Admin from './Admin'
import './App.css'

const API = 'http://127.0.0.1:8000/api'
const COLORS = { green: '#16a34a', yellow: '#ca8a04', red: '#dc2626' }
const LABELS = { green: 'An toàn', yellow: 'Biên mỏng', red: 'Lỗ' }

export default function App() {
  const [token, setToken] = useState(localStorage.getItem('token') || '')
  const [auth, setAuth] = useState({ email: '', password: '' })
  const [form, setForm] = useState({ category: '', cost: 50000, shipping: 5000, target_margin: 0.1, voucher_rate: 0, return_rate: 0, return_cost: 0, freeship_xtra: false, voucher_xtra: false })
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [tab, setTab] = useState('pricing')
  const [role, setRole] = useState(localStorage.getItem('role') || 'seller')

  async function login(register) {
    setError('')
    if (register) {
      const r = await fetch(`${API}/auth/register`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(auth) })
      if (!r.ok) return setError((await r.json()).detail)
    }
    const r = await fetch(`${API}/auth/login`, { method: 'POST', body: new URLSearchParams({ username: auth.email, password: auth.password }) })
    const d = await r.json()
    if (!r.ok) return setError(d.detail)
    localStorage.setItem('token', d.access_token)
    localStorage.setItem('role', d.role)
    setRole(d.role)
    setTab('pricing')
    setToken(d.access_token)
  }

  async function simulate(e) {
    e.preventDefault()
    setError('')
    const r = await fetch(`${API}/pricing/simulate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify(form),
    })
    const d = await r.json()
    if (!r.ok) { setResult(null); return setError(d.detail) }
    setResult(d)
  }

  const set = (k, num) => (e) => setForm({ ...form, [k]: num ? Number(e.target.value) : e.target.value })

  if (!token) {
    return (
      <main>
        <h1>Shopee Launchpad</h1>
        <input placeholder="Email" value={auth.email} onChange={(e) => setAuth({ ...auth, email: e.target.value })} />
        <input type="password" placeholder="Mật khẩu" value={auth.password} onChange={(e) => setAuth({ ...auth, password: e.target.value })} />
        <button onClick={() => login(false)}>Đăng nhập</button>
        <button onClick={() => login(true)}>Đăng ký</button>
        {error && <p className="err">{error}</p>}
      </main>
    )
  }

  const sim = result?.simulation
  const nav = (
    <nav>
      <button className={tab === 'pricing' ? 'on' : ''} onClick={() => setTab('pricing')}>Định giá</button>
      <button className={tab === 'listing' ? 'on' : ''} onClick={() => setTab('listing')}>Niêm yết</button>
      <button className={tab === 'bundling' ? 'on' : ''} onClick={() => setTab('bundling')}>Combo</button>
      {role === 'admin' && <button className={tab === 'admin' ? 'on' : ''} onClick={() => setTab('admin')}>Quản trị</button>}
      <button onClick={() => { localStorage.removeItem('token'); localStorage.removeItem('role'); setToken('') }}>Đăng xuất</button>
    </nav>
  )
  if (tab === 'admin' && role === 'admin') {
    return <main>{nav}<Admin token={token} /></main>
  }
  if (tab === 'listing') {
    return <main>{nav}<Listing token={token} /></main>
  }
  if (tab === 'bundling') {
    return <main>{nav}<Bundling token={token} /></main>
  }
  return (
    <main>
      {nav}
      <h1>Máy tính định giá an toàn</h1>
      <form onSubmit={simulate}>
        <label>Ngành hàng<input value={form.category} onChange={set('category')} required /></label>
        <label>Giá vốn (đ)<input type="number" value={form.cost} onChange={set('cost', true)} /></label>
        <label>Phí ship shop chịu (đ)<input type="number" value={form.shipping} onChange={set('shipping', true)} /></label>
        <label>Biên lợi nhuận mục tiêu (0.1 = 10%)<input type="number" step="any" value={form.target_margin} onChange={set('target_margin', true)} /></label>
        <label>Voucher shop (0.05 = 5%)<input type="number" step="any" value={form.voucher_rate} onChange={set('voucher_rate', true)} /></label>
        <label className="check"><input type="checkbox" checked={form.freeship_xtra} onChange={(e) => setForm({ ...form, freeship_xtra: e.target.checked })} /> Tham gia Freeship Xtra</label>
        <label className="check"><input type="checkbox" checked={form.voucher_xtra} onChange={(e) => setForm({ ...form, voucher_xtra: e.target.checked })} /> Tham gia Voucher Xtra</label>
        <label>Tỷ lệ hoàn đơn<input type="number" step="any" value={form.return_rate} onChange={set('return_rate', true)} /></label>
        <label>Chi phí mỗi đơn hoàn (đ)<input type="number" value={form.return_cost} onChange={set('return_cost', true)} /></label>
        <button>Tính</button>
      </form>
      {error && <p className="err">{error}</p>}
      {result && (
        <section>
          <p>Giá hòa vốn: <b>{result.breakeven_price.toLocaleString()}đ</b></p>
          <p>Giá đề xuất: <b>{result.target_price.toLocaleString()}đ</b></p>
          <p>Lợi nhuận/đơn: <b>{sim.profit_per_order.toLocaleString()}đ</b> (biên {(sim.margin * 100).toFixed(1)}%)</p>
          <p>Kỳ vọng sau hoàn đơn: <b>{sim.expected_profit.toLocaleString()}đ</b></p>
          <p style={{ color: COLORS[sim.status], fontWeight: 700 }}>● {LABELS[sim.status]}</p>
          <details>
            <summary>Chi tiết từng khoản (đ/đơn)</summary>
            <ul>
              <li>Phí cố định: {sim.breakdown.commission.toLocaleString()}</li>
              <li>Phí thanh toán: {sim.breakdown.payment.toLocaleString()}</li>
              <li>Phí dịch vụ Xtra: {sim.breakdown.service.toLocaleString()}</li>
              <li>Phí hạ tầng: {sim.breakdown.fixed_fee.toLocaleString()}</li>
              <li>Voucher shop: {sim.breakdown.voucher.toLocaleString()}</li>
              <li>Giá vốn: {sim.breakdown.cost.toLocaleString()}</li>
              <li>Ship shop chịu: {sim.breakdown.shipping.toLocaleString()}</li>
            </ul>
          </details>
          <small>Bảng phí áp dụng từ {result.fee_effective_date}</small>
        </section>
      )}
    </main>
  )
}
