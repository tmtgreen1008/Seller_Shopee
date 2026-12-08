import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { FileSpreadsheet, Upload } from 'lucide-react'
import { api, fmtDate, pct, vnd } from '../api'
import { useAuth } from '../auth'
import { Alert, Empty, Field, NumberInput, PageHead } from '../ui'

const PARTS = [
  ['platform', 'Phí sàn'], ['cost', 'Giá vốn'], ['shipping', 'Ship shop chịu'], ['packing', 'Đóng gói, nhân công'],
  ['fulfillment', 'Phí xử lý FBS'], ['storage', 'Phí lưu kho'], ['long_term', 'Lưu kho dài hạn'], ['inbound', 'Phí nhập kho'],
]

function Compare() {
  const { me } = useAuth()
  const [cats, setCats] = useState([])
  const [products, setProducts] = useState([])
  const [f, setF] = useState({
    category: me.shop?.category || '', price: 120000, cost: 50000, weight_g: 300, length_cm: 20, width_cm: 15, height_cm: 5,
    daily_sales: 10, cover_days: 30, self_ship_cost: 0, self_pack_cost: 5000, fbs_ship_cost: 0, uplift: 10,
    freeship_xtra: me.shop?.freeship_xtra || false, voucher_xtra: me.shop?.voucher_xtra || false,
  })
  const [res, setRes] = useState(null)
  const [error, setError] = useState('')
  const set = (k) => (v) => setF((x) => ({ ...x, [k]: v }))

  useEffect(() => {
    api('/categories').then(setCats).catch(() => {})
    api('/products').then(setProducts).catch(() => {})
  }, [])

  const body = useMemo(() => {
    const n = (v) => (v === '' ? 0 : +v)
    return { ...f, price: n(f.price), cost: n(f.cost), weight_g: n(f.weight_g), length_cm: n(f.length_cm), width_cm: n(f.width_cm),
      height_cm: n(f.height_cm), daily_sales: n(f.daily_sales), cover_days: n(f.cover_days) || 1, self_ship_cost: n(f.self_ship_cost),
      self_pack_cost: n(f.self_pack_cost), fbs_ship_cost: n(f.fbs_ship_cost), fbs_uplift: n(f.uplift) / 100 }
  }, [f])

  useEffect(() => {
    if (!f.category || !(body.price > 0) || !(body.daily_sales > 0)) return
    let live = true
    const t = setTimeout(() => {
      api('/fbs/compare', { method: 'POST', body })
        .then((r) => { if (live) { setRes(r); setError('') } })
        .catch((e) => { if (live) { setRes(null); setError(e.message) } })
    }, 300)
    return () => { live = false; clearTimeout(t) }
  }, [body, f.category])

  function pick(id) {
    const p = products.find((x) => String(x.id) === id)
    if (p) setF((x) => ({ ...x, cost: p.cost, price: p.price || x.price, weight_g: p.weight_g, length_cm: p.length_cm, width_cm: p.width_cm, height_cm: p.height_cm }))
  }

  const better = res?.better
  return (
    <div className="grid-2">
      <section className="panel stack">
        {products.length > 0 && (
          <Field label="Lấy thông số từ danh mục">
            <select className="select" defaultValue="" onChange={(e) => pick(e.target.value)}>
              <option value="">Chọn sản phẩm</option>
              {products.map((p) => <option key={p.id} value={p.id}>{p.sku} · {p.name}</option>)}
            </select>
          </Field>
        )}
        <Field label="Ngành hàng">
          <select className="select" value={f.category} onChange={(e) => set('category')(e.target.value)}>
            <option value="">Chọn ngành hàng</option>
            {cats.map((c) => <option key={c}>{c}</option>)}
          </select>
        </Field>
        <div className="cols-2">
          <Field label="Giá bán"><NumberInput value={f.price} onChange={set('price')} suffix="đ" /></Field>
          <Field label="Giá vốn"><NumberInput value={f.cost} onChange={set('cost')} suffix="đ" /></Field>
          <Field label="Khối lượng đóng gói"><NumberInput value={f.weight_g} onChange={set('weight_g')} suffix="g" /></Field>
          <Field label="Bán mỗi ngày" hint="Số đơn trung bình hiện tại"><NumberInput value={f.daily_sales} onChange={set('daily_sales')} /></Field>
          <Field label="Dài"><NumberInput value={f.length_cm} onChange={set('length_cm')} suffix="cm" /></Field>
          <Field label="Rộng"><NumberInput value={f.width_cm} onChange={set('width_cm')} suffix="cm" /></Field>
          <Field label="Cao"><NumberInput value={f.height_cm} onChange={set('height_cm')} suffix="cm" /></Field>
          <Field label="Gửi kho đủ bán" hint="Càng lâu càng tốn phí lưu kho"><NumberInput value={f.cover_days} onChange={set('cover_days')} suffix="ngày" min={1} /></Field>
        </div>
        <h2 style={{ marginTop: 4 }}>Khi tự giao</h2>
        <div className="cols-2">
          <Field label="Đóng gói, nhân công mỗi đơn" hint="Hộp, băng keo, công đóng"><NumberInput value={f.self_pack_cost} onChange={set('self_pack_cost')} suffix="đ" /></Field>
          <Field label="Ship shop chịu mỗi đơn"><NumberInput value={f.self_ship_cost} onChange={set('self_ship_cost')} suffix="đ" /></Field>
        </div>
        <h2 style={{ marginTop: 4 }}>Khi dùng FBS</h2>
        <div className="cols-2">
          <Field label="Đơn tăng thêm kỳ vọng" hint="Bạn tự ước lượng, ví dụ nhờ giao nhanh"><NumberInput value={f.uplift} onChange={set('uplift')} suffix="%" max={500} /></Field>
          <Field label="Ship shop chịu mỗi đơn"><NumberInput value={f.fbs_ship_cost} onChange={set('fbs_ship_cost')} suffix="đ" /></Field>
        </div>
      </section>

      <div>
        {!f.category && <section className="panel"><Empty title="Chọn ngành hàng để so sánh">Phí sàn khác nhau theo ngành nên cần biết ngành trước.</Empty></section>}
        {error && <Alert kind="bad">{error}</Alert>}
        {res && (
          <section className="panel">
            <div className="kpis" style={{ gridTemplateColumns: '1fr 1fr' }}>
              {[['self', 'Tự giao'], ['fbs', 'FBS']].map(([k, label]) => (
                <div className="kpi" key={k}>
                  <small>{label}{better === k ? ' · lời hơn' : ''}</small>
                  <div className="v">{better === k ? <span className="mark">{vnd(res[k].profit_per_month)}</span> : vnd(res[k].profit_per_month)}</div>
                  <small>mỗi tháng · {res[k].orders_per_month} đơn × {vnd(res[k].profit_per_order)}</small>
                </div>
              ))}
            </div>
            {better === 'equal' ? <Alert kind="info">Hai cách cho lợi nhuận tháng như nhau.</Alert> : (
              <Alert kind={better === 'fbs' ? 'ok' : 'warn'}>
                {better === 'fbs' ? 'Dùng FBS' : 'Tự giao'} lời hơn {vnd(Math.abs(res.monthly_difference))} mỗi tháng với giả định hiện tại.
                {res.breakeven_uplift !== null && (res.breakeven_uplift > 0
                  ? ` FBS cần tăng ít nhất ${pct(res.breakeven_uplift)} số đơn để hòa với tự giao.`
                  : ' Kể cả không tăng đơn, FBS vẫn không kém tự giao.')}
                {res.breakeven_uplift === null && ' Với mức giá này FBS đang lỗ trên mỗi đơn.'}
              </Alert>
            )}
            <h3 style={{ margin: '20px 0 8px' }}>Chi phí mỗi đơn</h3>
            <div className="table-wrap">
              <table>
                <thead><tr><th>Khoản</th><th className="r">Tự giao</th><th className="r">FBS</th></tr></thead>
                <tbody>
                  {PARTS.map(([k, label]) => {
                    const a = res.self.breakdown[k], b = res.fbs.breakdown[k]
                    if (!a && !b) return null
                    return <tr key={k}><td>{label}</td><td className="r">{a ? vnd(a) : '–'}</td><td className="r">{b ? vnd(b) : '–'}</td></tr>
                  })}
                  <tr><td><b>Lợi nhuận mỗi đơn</b></td><td className="r"><b>{vnd(res.self.profit_per_order)}</b></td><td className="r"><b>{vnd(res.fbs.profit_per_order)}</b></td></tr>
                </tbody>
              </table>
            </div>
            <small className="muted" style={{ display: 'block', marginTop: 12 }}>Biểu phí FBS áp dụng từ {res.fbs_fee_effective_date}. Phí lưu kho tính theo thời gian nằm kho trung bình bằng một nửa số ngày đủ bán.</small>
          </section>
        )}
      </div>
    </div>
  )
}

const STATUS = {
  long_term_risk: ['bad', 'Nguy cơ phí lưu kho dài hạn'],
  reorder: ['warn', 'Cần gửi thêm hàng'],
  ok: ['ok', 'Đủ hàng'],
  no_sales: ['neutral', 'Chưa bán'],
}

function Plan() {
  const [file, setFile] = useState(null)
  const [p, setP] = useState({ lead: 7, cover: 30, service: '0.95' })
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function run(e) {
    e.preventDefault()
    if (!file) return setError('Hãy chọn file đơn hàng có cột ngày đặt hàng.')
    setError(''); setBusy(true)
    const form = new FormData(); form.append('file', file)
    const qs = new URLSearchParams({ lead_time_days: p.lead || 0, cover_days: p.cover || 1, service_level: p.service })
    try { setData(await api(`/fbs/plan?${qs}`, { method: 'POST', form })) }
    catch (err) { setError(err.message); setData(null) }
    finally { setBusy(false) }
  }

  const counts = data ? data.rows.reduce((m, r) => ({ ...m, [r.status]: (m[r.status] || 0) + 1 }), {}) : {}
  const notInCatalog = data ? data.rows.filter((r) => !r.in_catalog).length : 0

  return (
    <>
      <form className="panel stack" onSubmit={run}>
        <label className="drop">
          <input type="file" accept=".csv,.xlsx,.xlsm" onChange={(e) => { setFile(e.target.files[0]); setData(null) }} />
          {file ? <><FileSpreadsheet size={26} /><div><b>{file.name}</b></div><small className="muted">Bấm để chọn file khác</small></>
            : <><Upload size={26} /><div><b>Chọn file đơn hàng</b></div><small className="muted">Cần cột ngày đặt hàng, tên sản phẩm hoặc SKU; có cột số lượng thì càng chính xác</small></>}
        </label>
        <div className="cols-2">
          <Field label="Thời gian hàng về tới kho" hint="Từ lúc đặt nhà cung cấp tới khi FBS nhận"><NumberInput value={p.lead} onChange={(v) => setP({ ...p, lead: v })} suffix="ngày" /></Field>
          <Field label="Gửi kho đủ bán" hint="Mỗi lần gửi đủ cho bao nhiêu ngày"><NumberInput value={p.cover} onChange={(v) => setP({ ...p, cover: v })} suffix="ngày" min={1} /></Field>
          <Field label="Mức tránh hết hàng" hint="Càng cao càng cần tồn an toàn nhiều">
            <select className="select" value={p.service} onChange={(e) => setP({ ...p, service: e.target.value })}>
              <option value="0.9">90%</option><option value="0.95">95%</option><option value="0.98">98%</option><option value="0.99">99%</option>
            </select>
          </Field>
        </div>
        {error && <Alert kind="bad">{error}</Alert>}
        <div><button className="btn" disabled={busy}>{busy ? 'Đang tính…' : 'Lập kế hoạch'}</button></div>
      </form>

      {data && (
        <section className="panel">
          <div className="panel-head">
            <h2>Kế hoạch cho {data.rows.length} SKU</h2>
            <small className="muted">Dữ liệu {data.n_days} ngày, {fmtDate(data.start)} đến {fmtDate(data.end)}, khớp theo cột “{data.item_column}”</small>
          </div>
          <div className="row" style={{ marginBottom: 14, gap: 8 }}>
            {Object.entries(STATUS).map(([k, [cls, label]]) => counts[k] ? <span key={k} className={`badge ${cls}`}>{label}: {counts[k]}</span> : null)}
          </div>
          {notInCatalog > 0 && <div style={{ marginBottom: 14 }}><Alert kind="info">{notInCatalog} SKU chưa có trong <Link to="/products">danh mục sản phẩm</Link>, nên hệ thống coi tồn kho FBS bằng 0 và chưa tính được phí lưu kho.</Alert></div>}
          <div className="table-wrap">
            <table>
              <thead><tr><th>SKU</th><th>Tình trạng</th><th className="r">Bán / ngày</th><th className="r">Tồn FBS</th><th className="r">Còn đủ</th><th className="r">Tồn an toàn</th><th className="r">Điểm đặt lại</th><th className="r">Nên gửi ngay</th><th className="r">Phí lưu kho / tháng</th></tr></thead>
              <tbody>
                {data.rows.map((r) => (
                  <tr key={r.sku}>
                    <td className="wrap"><b>{r.sku}</b>{r.name && r.name !== r.sku && <><br /><small className="muted">{r.name}</small></>}</td>
                    <td><span className={`badge ${STATUS[r.status][0]}`}>{STATUS[r.status][1]}</span></td>
                    <td className="r">{r.avg_daily}</td><td className="r">{r.on_hand}</td>
                    <td className="r">{r.days_of_stock_now === null ? '–' : `${r.days_of_stock_now} ngày`}</td>
                    <td className="r">{r.safety_stock}</td><td className="r">{r.reorder_point}</td>
                    <td className="r"><b>{r.send_qty}</b></td>
                    <td className="r">{r.storage_cost_month === null ? '–' : vnd(r.storage_cost_month)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <small className="muted" style={{ display: 'block', marginTop: 12, maxWidth: '80ch' }}>
            Tồn an toàn = hệ số theo mức tránh hết hàng × độ dao động bán mỗi ngày × √(thời gian hàng về). Điểm đặt lại = bán mỗi ngày × thời gian hàng về + tồn an toàn. Khi tồn chạm điểm đặt lại, nên gửi = bán mỗi ngày × số ngày đủ bán + tồn an toàn − tồn hiện có; chưa chạm thì chưa cần gửi.
            {data.long_term_after_days && ` Cảnh báo dài hạn khi lượng hàng sau khi gửi đủ bán quá ${data.long_term_after_days} ngày.`}
          </small>
        </section>
      )}
    </>
  )
}

export default function Fbs() {
  const [tab, setTab] = useState('compare')
  return (
    <>
      <PageHead title="Gửi kho FBS">
        FBS là dịch vụ gửi hàng vào kho Shopee để sàn đóng gói và giao. Bạn đỡ công đóng gói nhưng trả phí xử lý và phí lưu kho. Hai công cụ dưới đây giúp quyết định có nên dùng FBS và gửi bao nhiêu hàng.
      </PageHead>
      <div className="tabs" role="tablist">
        <button role="tab" aria-selected={tab === 'compare'} className={tab === 'compare' ? 'on' : ''} onClick={() => setTab('compare')}>FBS hay tự giao</button>
        <button role="tab" aria-selected={tab === 'plan'} className={tab === 'plan' ? 'on' : ''} onClick={() => setTab('plan')}>Kế hoạch gửi kho</button>
      </div>
      {tab === 'compare' ? <Compare /> : <Plan />}
    </>
  )
}
