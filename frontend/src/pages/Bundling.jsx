import { useState } from 'react'
import { Download, FileSpreadsheet, Upload } from 'lucide-react'
import { api, download, pct } from '../api'
import { Alert, Empty, Field, NumberInput, PageHead, useToast } from '../ui'

export default function Bundling() {
  const toast = useToast()
  const [file, setFile] = useState(null)
  const [over, setOver] = useState(false)
  const [p, setP] = useState({ support: 2, confidence: 30, lift: 1 })
  const [discount, setDiscount] = useState(5)
  const [data, setData] = useState(null)
  const [bench, setBench] = useState(null)
  const [supports, setSupports] = useState('10, 5, 2, 1')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState('')

  const pick = (fl) => { if (fl) { setFile(fl); setData(null); setBench(null); setError('') } }

  async function analyze(e) {
    e.preventDefault()
    if (!file) return setError('Hãy chọn file đơn hàng (.csv hoặc .xlsx) trước.')
    setError(''); setBusy('analyze')
    const form = new FormData(); form.append('file', file)
    const qs = new URLSearchParams({ min_support: p.support / 100, min_confidence: p.confidence / 100, min_lift: p.lift })
    try { setData(await api(`/bundling/analyze?${qs}`, { method: 'POST', form })) }
    catch (err) { setError(err.message); setData(null) }
    finally { setBusy('') }
  }

  async function runBench() {
    if (!file) return setError('Hãy chọn file đơn hàng trước.')
    setError(''); setBusy('bench')
    const form = new FormData(); form.append('file', file)
    const list = supports.split(/[,;\s]+/).filter(Boolean).map((x) => Number(x) / 100)
    if (!list.length || list.length > 8 || list.some((x) => !(x >= 0.01 && x <= 1))) { setBusy(''); return setError('Nhập 1 đến 8 mức tần suất, mỗi mức từ 1% đến 100%. Dưới 1% Apriori chạy rất lâu.') }
    try { setBench(await api(`/bundling/benchmark?supports=${list.join(',')}`, { method: 'POST', form })) }
    catch (err) { setError(err.message) }
    finally { setBusy('') }
  }

  async function exportXlsx() {
    const res = await api('/bundling/export', { method: 'POST', body: { rules: data.rules, discount_pct: discount / 100 }, raw: true })
    download(await res.blob(), 'combo_goi_y.xlsx')
    toast('Đã tải file Excel')
  }

  const maxMs = bench ? Math.max(...bench.rows.flatMap((r) => [r.fpgrowth_ms, r.apriori_ms]), 0.01) : 1

  return (
    <>
      <PageHead title="Combo từ đơn hàng">
        Tải file đơn hàng xuất từ Kênh Người Bán. Hệ thống tìm những sản phẩm hay được mua cùng nhau bằng thuật toán FP-Growth để bạn ghép combo hoặc tặng kèm.
      </PageHead>

      <form className="panel stack" onSubmit={analyze}>
        <label className={`drop ${over ? 'over' : ''}`} onDragOver={(e) => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)}
          onDrop={(e) => { e.preventDefault(); setOver(false); pick(e.dataTransfer.files[0]) }}>
          <input type="file" accept=".csv,.xlsx,.xlsm" onChange={(e) => pick(e.target.files[0])} />
          {file ? <><FileSpreadsheet size={26} /><div><b>{file.name}</b></div><small className="muted">{(file.size / 1024).toFixed(0)} KB · bấm để chọn file khác</small></>
            : <><Upload size={26} /><div><b>Kéo thả file vào đây hoặc bấm để chọn</b></div><small className="muted">CSV hoặc Excel, cần có cột mã đơn hàng và tên sản phẩm (hoặc SKU)</small></>}
        </label>

        <div className="cols-2">
          <Field label="Tần suất tối thiểu" hint="Tỷ lệ đơn chứa cả nhóm sản phẩm"><NumberInput value={p.support} onChange={(v) => setP({ ...p, support: v })} suffix="%" min={0.1} max={100} required /></Field>
          <Field label="Độ tin cậy tối thiểu" hint="Mua A thì bao nhiêu % mua thêm B"><NumberInput value={p.confidence} onChange={(v) => setP({ ...p, confidence: v })} suffix="%" max={100} required /></Field>
          <Field label="Lift tối thiểu" hint="Lớn hơn 1 nghĩa là mua cùng nhiều hơn ngẫu nhiên"><NumberInput value={p.lift} onChange={(v) => setP({ ...p, lift: v })} required /></Field>
        </div>
        {error && <Alert kind="bad">{error}</Alert>}
        <div className="row"><button className="btn" disabled={!!busy}>{busy === 'analyze' ? 'Đang phân tích…' : 'Tìm combo'}</button></div>
      </form>

      {data && (
        <section className="panel">
          <div className="panel-head">
            <h2>{data.rules.length} gợi ý ghép combo</h2>
            <small className="muted">{data.n_orders.toLocaleString('vi-VN')} đơn, trong đó {data.n_multi_item_orders.toLocaleString('vi-VN')} đơn có từ 2 sản phẩm · chạy trong {data.runtime_ms} ms</small>
          </div>
          {data.rules.length === 0 ? (
            <Empty title="Chưa tìm thấy nhóm nào">Hãy giảm tần suất hoặc độ tin cậy tối thiểu. Shop ít đơn thường cần ngưỡng thấp hơn.</Empty>
          ) : (
            <>
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Nếu khách mua</th><th>Gợi ý mua kèm</th><th className="r">Tần suất</th><th>Độ tin cậy</th><th className="r">Lift</th></tr></thead>
                  <tbody>
                    {data.rules.map((r, i) => (
                      <tr key={i}>
                        <td>{r.antecedents.join(', ')}</td><td><b>{r.consequents.join(', ')}</b></td>
                        <td className="r">{pct(r.support)}</td>
                        <td><span className="meter"><i style={{ width: `${r.confidence * 100}%` }} /></span>{pct(r.confidence, 0)}</td>
                        <td className="r num">{r.lift}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="row" style={{ marginTop: 16 }}>
                <Field label="Giảm giá khi mua combo"><NumberInput value={discount} onChange={setDiscount} suffix="%" max={90} /></Field>
                <button className="btn" style={{ alignSelf: 'flex-end' }} onClick={exportXlsx}><Download size={16} />Tải Excel combo</button>
              </div>
              <small className="muted" style={{ display: 'block', marginTop: 10 }}>Cột trong file Excel là cấu trúc tạm. Hãy đối chiếu với file mẫu đăng hàng loạt tải từ Kênh Người Bán trước khi tải lên.</small>
            </>
          )}
        </section>
      )}

      <section className="panel stack">
        <div>
          <h2>So sánh FP-Growth và Apriori</h2>
          <p className="muted-2" style={{ marginTop: 4 }}>Chạy hai thuật toán trên cùng file ở nhiều mức tần suất để so thời gian và kiểm tra kết quả có giống nhau không.</p>
        </div>
        <div className="row" style={{ alignItems: 'flex-end' }}>
          <Field label="Các mức tần suất (%)" hint="Cách nhau bằng dấu phẩy, tối đa 8"><input className="input" style={{ width: 220 }} value={supports} onChange={(e) => setSupports(e.target.value)} /></Field>
          <button className="btn ghost" disabled={!!busy} onClick={runBench}>{busy === 'bench' ? 'Đang chạy…' : 'Chạy so sánh'}</button>
        </div>
        {bench && (bench.rows.length === 0 ? <Alert kind="warn">Dữ liệu quá ít để so sánh.</Alert> : (
          <>
            <small className="muted">{bench.n_orders.toLocaleString('vi-VN')} đơn, {bench.n_items} sản phẩm. Thời gian là trung vị của 3 lần chạy.</small>
            <div className="bars">
              {bench.rows.map((r) => (
                <div key={r.min_support} style={{ display: 'grid', gap: 4, marginBottom: 8 }}>
                  <div className="bar-row"><span>Tần suất ≥ {pct(r.min_support, 1)}</span><span /><small className="muted">{r.n_itemsets} nhóm {r.same_result ? '✓' : '✗'}</small></div>
                  <div className="bar-row"><span className="muted-2">FP-Growth</span><div><div className="bar" style={{ width: `${Math.max(r.fpgrowth_ms / maxMs * 100, 1)}%` }} /></div><span className="num">{r.fpgrowth_ms} ms</span></div>
                  <div className="bar-row"><span className="muted-2">Apriori</span><div><div className="bar alt" style={{ width: `${Math.max(r.apriori_ms / maxMs * 100, 1)}%` }} /></div><span className="num">{r.apriori_ms} ms</span></div>
                </div>
              ))}
            </div>
            <small className="muted">✓ nghĩa là hai thuật toán cho đúng cùng tập nhóm sản phẩm. FP-Growth thường lợi thế khi tần suất thấp và dữ liệu lớn; với dữ liệu nhỏ, Apriori có thể nhanh hơn.</small>
          </>
        ))}
      </section>
    </>
  )
}
