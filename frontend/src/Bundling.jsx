import { useState } from 'react'

const API = 'http://127.0.0.1:8000/api'

export default function Bundling({ token }) {
  const [file, setFile] = useState(null)
  const [params, setParams] = useState({ min_support: 0.02, min_confidence: 0.3, min_lift: 1 })
  const [discount, setDiscount] = useState(0.05)
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [bench, setBench] = useState(null)
  const [supports, setSupports] = useState('0.1,0.05,0.02,0.01')

  const headers = { Authorization: `Bearer ${token}` }
  const setP = (k) => (e) => setParams({ ...params, [k]: Number(e.target.value) })

  async function analyze(e) {
    e.preventDefault()
    if (!file) return setError('Hãy chọn file đơn hàng (.csv hoặc .xlsx)')
    setError(''); setLoading(true); setData(null)
    const fd = new FormData()
    fd.append('file', file)
    const qs = new URLSearchParams(params).toString()
    try {
      const r = await fetch(`${API}/bundling/analyze?${qs}`, { method: 'POST', headers, body: fd })
      const d = await r.json()
      if (!r.ok) setError(d.detail)
      else setData(d)
    } catch {
      setError('Không kết nối được backend')
    } finally {
      setLoading(false)
    }
  }

  async function runBenchmark() {
    if (!file) return setError('Hãy chọn file đơn hàng (.csv hoặc .xlsx)')
    setError(''); setLoading(true); setBench(null)
    const fd = new FormData()
    fd.append('file', file)
    try {
      const r = await fetch(`${API}/bundling/benchmark?supports=${encodeURIComponent(supports)}`, { method: 'POST', headers, body: fd })
      const d = await r.json()
      if (!r.ok) setError(d.detail)
      else setBench(d)
    } catch {
      setError('Không kết nối được backend')
    } finally {
      setLoading(false)
    }
  }

  async function exportXlsx() {
    const r = await fetch(`${API}/bundling/export`, {
      method: 'POST',
      headers: { ...headers, 'Content-Type': 'application/json' },
      body: JSON.stringify({ rules: data.rules, discount_pct: discount }),
    })
    if (!r.ok) return setError('Xuất Excel thất bại')
    const url = URL.createObjectURL(await r.blob())
    const a = document.createElement('a')
    a.href = url
    a.download = 'combo_goi_y.xlsx'
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <>
      <h1>Gợi ý combo từ đơn hàng (FP-Growth)</h1>
      <form onSubmit={analyze}>
        <label>File đơn hàng (.csv / .xlsx)
          <input type="file" accept=".csv,.xlsx,.xlsm" onChange={(e) => setFile(e.target.files[0])} />
        </label>
        <label>Min support (0.02 = 2% số đơn)
          <input type="number" step="0.01" min="0.001" max="1" value={params.min_support} onChange={setP('min_support')} />
        </label>
        <label>Min confidence
          <input type="number" step="0.05" min="0" max="1" value={params.min_confidence} onChange={setP('min_confidence')} />
        </label>
        <label>Min lift
          <input type="number" step="0.1" min="0" value={params.min_lift} onChange={setP('min_lift')} />
        </label>
        <button disabled={loading}>{loading ? 'Đang phân tích…' : 'Phân tích'}</button>
      </form>
      {error && <p className="err">{error}</p>}

      <section>
        <h3>So sánh FP-Growth và Apriori</h3>
        <label>Các mức min support (cách nhau bằng dấu phẩy, tối đa 8)
          <input value={supports} onChange={(e) => setSupports(e.target.value)} />
        </label>
        <button type="button" disabled={loading} onClick={runBenchmark}>Chạy so sánh trên file đã chọn</button>
        {bench && (
          bench.rows.length === 0 ? <p>Dữ liệu quá ít để so sánh.</p> : (
            <>
              <p><small>{bench.n_orders} đơn, {bench.n_items} sản phẩm. Thời gian là trung vị của 3 lần chạy.</small></p>
              <table>
                <thead><tr><th>Min support</th><th>Số tập phổ biến</th><th>FP-Growth (ms)</th><th>Apriori (ms)</th><th>Apriori / FP-Growth</th><th>Kết quả giống nhau</th></tr></thead>
                <tbody>
                  {bench.rows.map((r) => (
                    <tr key={r.min_support}>
                      <td>{r.min_support}</td><td>{r.n_itemsets}</td><td>{r.fpgrowth_ms}</td><td>{r.apriori_ms}</td>
                      <td>{r.speedup ?? '-'}×</td><td>{r.same_result ? '✓' : '✗'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )
        )}
      </section>

      {data && (
        <section>
          <p>
            {data.n_orders} đơn, trong đó {data.n_multi_item_orders} đơn có từ 2 sản phẩm.
            Thời gian FP-Growth: {data.runtime_ms} ms. Tìm được <b>{data.rules.length}</b> luật.
          </p>
          {data.rules.length === 0 ? (
            <p>Không có luật nào. Thử giảm min support hoặc min confidence.</p>
          ) : (
            <>
              <table>
                <thead>
                  <tr><th>Nếu mua</th><th>Thì mua kèm</th><th>Support</th><th>Confidence</th><th>Lift</th></tr>
                </thead>
                <tbody>
                  {data.rules.map((r, i) => (
                    <tr key={i}>
                      <td>{r.antecedents.join(', ')}</td>
                      <td>{r.consequents.join(', ')}</td>
                      <td>{(r.support * 100).toFixed(1)}%</td>
                      <td>{(r.confidence * 100).toFixed(1)}%</td>
                      <td>{r.lift}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <label>Giảm giá combo (0.05 = 5%)
                <input type="number" step="0.01" min="0" max="0.99" value={discount} onChange={(e) => setDiscount(Number(e.target.value))} />
              </label>
              <button onClick={exportXlsx}>Xuất Excel combo</button>
            </>
          )}
        </section>
      )}
    </>
  )
}
