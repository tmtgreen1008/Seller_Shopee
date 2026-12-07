import { useEffect, useState, useCallback } from 'react'

const API = 'http://127.0.0.1:8000/api'
const pct = (x) => `${(x * 100).toFixed(1)}%`
const FEE0 = { category: '', commission_rate: 0.08, payment_rate: 0.05, freeship_xtra_rate: 0.06, voucher_xtra_rate: 0.03, fixed_fee: 3000, effective_date: new Date().toISOString().slice(0, 10), note: '' }
const KW0 = { keyword: '', severity: 'medium', reason: '' }

export default function Admin({ token }) {
  const [fees, setFees] = useState([])
  const [kws, setKws] = useState([])
  const [fee, setFee] = useState(FEE0)
  const [kw, setKw] = useState(KW0)
  const [error, setError] = useState('')

  const call = useCallback(async (path, method = 'GET', body) => {
    const r = await fetch(`${API}${path}`, {
      method,
      headers: { Authorization: `Bearer ${token}`, ...(body ? { 'Content-Type': 'application/json' } : {}) },
      body: body ? JSON.stringify(body) : undefined,
    })
    const d = await r.json().catch(() => ({}))
    if (!r.ok) throw new Error(typeof d.detail === 'string' ? d.detail : 'Dữ liệu không hợp lệ')
    return d
  }, [token])

  const load = useCallback(async () => {
    try {
      setFees(await call('/fees'))
      setKws(await call('/compliance/keywords'))
    } catch (e) { setError(e.message) }
  }, [call])

  useEffect(() => { load() }, [load])

  async function act(fn) {
    setError('')
    try { await fn(); await load() } catch (e) { setError(e.message) }
  }

  const numSet = (k) => (e) => setFee({ ...fee, [k]: Number(e.target.value) })
  const rate = (k, label) => (
    <label>{label} (0.08 = 8%)<input type="number" step="0.005" min="0" max="0.99" value={fee[k]} onChange={numSet(k)} /></label>
  )

  return (
    <>
      <h1>Quản trị</h1>
      {error && <p className="err">{error}</p>}

      <h2>Bảng phí sàn</h2>
      <p><small>Muốn đổi mức phí: thêm dòng mới cùng ngành hàng với ngày hiệu lực mới (dòng cũ được giữ làm lịch sử). Hệ thống dùng dòng mới nhất đã tới hạn.</small></p>
      <table>
        <thead><tr><th>Ngành hàng</th><th>Cố định</th><th>Thanh toán</th><th>Freeship</th><th>Voucher</th><th>Phí/đơn</th><th>Hiệu lực</th><th></th></tr></thead>
        <tbody>
          {fees.map((f) => (
            <tr key={f.id}>
              <td>{f.category}</td><td>{pct(f.commission_rate)}</td><td>{pct(f.payment_rate)}</td>
              <td>{pct(f.freeship_xtra_rate)}</td><td>{pct(f.voucher_xtra_rate)}</td>
              <td>{f.fixed_fee.toLocaleString()}đ</td><td>{f.effective_date}</td>
              <td><button onClick={() => window.confirm(`Xóa dòng phí "${f.category}" (${f.effective_date})?`) && act(() => call(`/fees/${f.id}`, 'DELETE'))}>Xóa</button></td>
            </tr>
          ))}
        </tbody>
      </table>
      <form onSubmit={(e) => { e.preventDefault(); act(async () => { await call('/fees', 'POST', fee); setFee({ ...FEE0, effective_date: fee.effective_date }) }) }}>
        <label>Ngành hàng<input required value={fee.category} onChange={(e) => setFee({ ...fee, category: e.target.value })} /></label>
        {rate('commission_rate', 'Phí cố định')}
        {rate('payment_rate', 'Phí thanh toán')}
        {rate('freeship_xtra_rate', 'Freeship Xtra')}
        {rate('voucher_xtra_rate', 'Voucher Xtra')}
        <label>Phí hạ tầng / đơn (đ)<input type="number" min="0" value={fee.fixed_fee} onChange={numSet('fixed_fee')} /></label>
        <label>Ngày hiệu lực<input type="date" value={fee.effective_date} onChange={(e) => setFee({ ...fee, effective_date: e.target.value })} /></label>
        <label>Ghi chú / nguồn số liệu<input value={fee.note} onChange={(e) => setFee({ ...fee, note: e.target.value })} /></label>
        <button>Thêm dòng phí</button>
      </form>

      <h2>Từ khóa vi phạm</h2>
      <table>
        <thead><tr><th>Từ khóa</th><th>Mức độ</th><th>Lý do</th><th></th></tr></thead>
        <tbody>
          {kws.map((k) => (
            <tr key={k.id}>
              <td>{k.keyword}</td><td>{k.severity}</td><td>{k.reason}</td>
              <td><button onClick={() => act(() => call(`/compliance/keywords/${k.id}`, 'DELETE'))}>Xóa</button></td>
            </tr>
          ))}
        </tbody>
      </table>
      <form onSubmit={(e) => { e.preventDefault(); act(async () => { await call('/compliance/keywords', 'POST', kw); setKw(KW0) }) }}>
        <label>Từ khóa<input required value={kw.keyword} onChange={(e) => setKw({ ...kw, keyword: e.target.value })} /></label>
        <label>Mức độ
          <select value={kw.severity} onChange={(e) => setKw({ ...kw, severity: e.target.value })}>
            <option value="low">low</option><option value="medium">medium</option><option value="high">high</option>
          </select>
        </label>
        <label>Lý do<input value={kw.reason} onChange={(e) => setKw({ ...kw, reason: e.target.value })} /></label>
        <button>Thêm từ khóa</button>
      </form>
    </>
  )
}
