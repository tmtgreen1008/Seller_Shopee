import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { BookmarkPlus, RotateCcw, Trash2 } from 'lucide-react'
import { api, pct, vnd } from '../api'
import { useAuth } from '../auth'
import { Alert, Empty, Field, NumberInput, PageHead, STATUS, useToast } from '../ui'

const SEGMENTS = [
  ['cost', 'Giá vốn', (b) => b.cost],
  ['ship', 'Ship shop chịu', (b) => b.shipping],
  ['fee', 'Phí cố định + thanh toán', (b) => b.commission + b.payment],
  ['svc', 'Phí Xtra', (b) => b.service],
  ['fixed', 'Phí hạ tầng / đơn', (b) => b.fixed_fee],
  ['voucher', 'Voucher shop', (b) => b.voucher],
  ['fbsfee', 'Phí FBS (xử lý, lưu kho, nhập kho)', (b) => b.fbs || 0],
]

function FlowBar({ sim }) {
  const parts = SEGMENTS.map(([k, label, get]) => ({ k, label, v: get(sim.breakdown) }))
  const profit = sim.profit_per_order
  const total = parts.reduce((s, p) => s + p.v, 0) + Math.max(profit, 0)
  const all = [...parts, { k: profit >= 0 ? 'profit' : 'loss', label: profit >= 0 ? 'Lợi nhuận' : 'Lỗ', v: Math.abs(profit) }]
  return (
    <>
      <div className="flow-bar" role="img" aria-label="Phân chia giá bán thành các khoản chi phí và lợi nhuận">
        {all.filter((p) => p.v > 0 && (p.k !== 'loss')).map((p) => (
          <div key={p.k} className={`flow-seg ${p.k}`} style={{ flex: `${p.v / total} 1 0` }} title={`${p.label}: ${vnd(p.v)}`} />
        ))}
      </div>
      <div className="legend">
        {all.filter((p) => p.v > 0 || p.k === 'profit').map((p) => (
          <div key={p.k}>
            <span className="k"><i className={`sw flow-seg ${p.k}`} />{p.label}</span>
            <span className="num">{p.k === 'loss' ? '−' : ''}{vnd(p.v)}</span>
          </div>
        ))}
      </div>
    </>
  )
}

const INIT = {
  category: '', cost: 50000, shipping: 5000, margin: 10, voucher: 0,
  freeship_xtra: false, voucher_xtra: false, return_rate: 0, return_cost: 0, price: '',
  fulfillment: 'self', weight_g: 300, length_cm: 20, width_cm: 15, height_cm: 5, cover_days: 30,
}

export default function Pricing() {
  const { me } = useAuth()
  const toast = useToast()
  const [f, setF] = useState({
    ...INIT, category: me.shop?.category || '',
    freeship_xtra: me.shop?.freeship_xtra || false, voucher_xtra: me.shop?.voucher_xtra || false,
    fulfillment: me.shop?.uses_fbs ? 'fbs' : 'self',
  })
  const [cats, setCats] = useState([])
  const [products, setProducts] = useState([])
  const [res, setRes] = useState(null)
  const [error, setError] = useState('')
  const [saved, setSaved] = useState([])
  const seq = useRef(0)
  const set = (k) => (v) => setF((x) => ({ ...x, [k]: v }))

  const loadSaved = useCallback(() => api('/history?kind=pricing').then(setSaved).catch(() => {}), [])
  useEffect(() => {
    api('/categories').then(setCats).catch(() => {})
    api('/products').then(setProducts).catch(() => {})
    loadSaved()
  }, [loadSaved])

  function pick(id) {
    const p = products.find((x) => String(x.id) === id)
    if (p) setF((x) => ({ ...x, cost: p.cost, weight_g: p.weight_g, length_cm: p.length_cm, width_cm: p.width_cm, height_cm: p.height_cm, price: p.price || x.price }))
  }

  const body = useMemo(() => ({
    category: f.category, cost: +f.cost || 0, shipping: +f.shipping || 0,
    freeship_xtra: f.freeship_xtra, voucher_xtra: f.voucher_xtra,
    voucher_rate: (+f.voucher || 0) / 100, target_margin: (+f.margin || 0) / 100,
    return_rate: (+f.return_rate || 0) / 100, return_cost: +f.return_cost || 0,
    price: f.price === '' ? null : +f.price,
    fulfillment: f.fulfillment, weight_g: +f.weight_g || 0, length_cm: +f.length_cm || 0,
    width_cm: +f.width_cm || 0, height_cm: +f.height_cm || 0, cover_days: Math.max(+f.cover_days || 1, 1),
  }), [f])

  // Tự tính lại khi người dùng đổi số liệu (chờ 300ms để khỏi gọi liên tục)
  useEffect(() => {
    if (!f.category) return
    const id = ++seq.current
    const t = setTimeout(async () => {
      try {
        const r = await api('/pricing/simulate', { method: 'POST', body })
        if (id === seq.current) { setRes(r); setError('') }
      } catch (e) {
        if (id === seq.current) { setRes(null); setError(e.message) }
      }
    }, 300)
    return () => clearTimeout(t)
  }, [body, f.category])

  async function save() {
    const title = `${f.category}${f.fulfillment === 'fbs' ? ' (FBS)' : ''}: vốn ${vnd(f.cost)} → bán ${vnd(res.simulation.price)}`
    await api('/history', { method: 'POST', body: { kind: 'pricing', title, payload: { form: f, summary: { price: res.simulation.price, profit: res.simulation.profit_per_order, status: res.simulation.status } } } })
    toast('Đã lưu kịch bản'); loadSaved()
  }
  async function remove(id) { await api(`/history/${id}`, { method: 'DELETE' }); loadSaved() }

  const sim = res?.simulation
  const st = sim && STATUS[sim.status]

  return (
    <>
      <PageHead title="Định giá an toàn">
        Nhập giá vốn, hệ thống trừ đủ các loại phí sàn và cho biết giá nào thì có lời. Đổi bất kỳ ô nào để thấy kết quả cập nhật ngay.
      </PageHead>

      <div className="grid-2">
        <section className="panel stack">
          <h2>Sản phẩm</h2>
          {products.length > 0 && (
            <Field label="Lấy từ danh mục sản phẩm" hint="Điền sẵn giá vốn, khối lượng và kích thước">
              <select className="select" defaultValue="" onChange={(e) => pick(e.target.value)}>
                <option value="">Chọn sản phẩm</option>
                {products.map((p) => <option key={p.id} value={p.id}>{p.sku} · {p.name}</option>)}
              </select>
            </Field>
          )}
          <Field label="Ngành hàng" hint="Quyết định phí cố định áp dụng">
            <select className="select" value={f.category} onChange={(e) => set('category')(e.target.value)}>
              <option value="">Chọn ngành hàng</option>
              {cats.map((c) => <option key={c}>{c}</option>)}
            </select>
          </Field>
          <div className="cols-2">
            <Field label="Giá vốn"><NumberInput value={f.cost} onChange={set('cost')} suffix="đ" /></Field>
            <Field label="Ship shop chịu" hint="Phần vận chuyển shop trả"><NumberInput value={f.shipping} onChange={set('shipping')} suffix="đ" /></Field>
          </div>
          <div className="cols-2">
            <Field label="Biên lợi nhuận mong muốn" hint="Tính trên giá bán"><NumberInput value={f.margin} onChange={set('margin')} suffix="%" max={90} /></Field>
            <Field label="Voucher shop"><NumberInput value={f.voucher} onChange={set('voucher')} suffix="%" max={90} /></Field>
          </div>
          <label className="check">
            <input type="checkbox" checked={f.freeship_xtra} onChange={(e) => set('freeship_xtra')(e.target.checked)} />
            <span>Freeship Xtra</span>
          </label>
          <label className="check">
            <input type="checkbox" checked={f.voucher_xtra} onChange={(e) => set('voucher_xtra')(e.target.checked)} />
            <span>Voucher Xtra</span>
          </label>

          <h2 style={{ marginTop: 6 }}>Cách giao hàng</h2>
          <div className="choice" role="radiogroup" style={{ gridTemplateColumns: '1fr 1fr' }}>
            <label><input type="radio" name="ful" checked={f.fulfillment === 'self'} onChange={() => set('fulfillment')('self')} /><b>Tự giao</b><small className="muted">Shop tự đóng gói, gửi đơn vị vận chuyển</small></label>
            <label><input type="radio" name="ful" checked={f.fulfillment === 'fbs'} onChange={() => set('fulfillment')('fbs')} /><b>FBS</b><small className="muted">Hàng nằm kho Shopee, sàn đóng gói và giao</small></label>
          </div>
          {f.fulfillment === 'fbs' && (
            <div className="cols-2">
              <Field label="Khối lượng đóng gói"><NumberInput value={f.weight_g} onChange={set('weight_g')} suffix="g" /></Field>
              <Field label="Gửi kho đủ bán" hint="Ảnh hưởng phí lưu kho"><NumberInput value={f.cover_days} onChange={set('cover_days')} suffix="ngày" min={1} /></Field>
              <Field label="Dài"><NumberInput value={f.length_cm} onChange={set('length_cm')} suffix="cm" /></Field>
              <Field label="Rộng"><NumberInput value={f.width_cm} onChange={set('width_cm')} suffix="cm" /></Field>
              <Field label="Cao"><NumberInput value={f.height_cm} onChange={set('height_cm')} suffix="cm" /></Field>
            </div>
          )}

          <h2 style={{ marginTop: 6 }}>Kịch bản rủi ro</h2>
          <div className="cols-2">
            <Field label="Tỷ lệ hoàn đơn"><NumberInput value={f.return_rate} onChange={set('return_rate')} suffix="%" max={90} /></Field>
            <Field label="Chi phí mỗi đơn hoàn" hint="Ship 2 chiều, hàng hỏng…"><NumberInput value={f.return_cost} onChange={set('return_cost')} suffix="đ" /></Field>
          </div>
          <Field label="Thử một mức giá bán" hint="Để trống để dùng giá đề xuất">
            <div className="row" style={{ flexWrap: 'nowrap' }}>
              <NumberInput value={f.price} onChange={set('price')} suffix="đ" placeholder={res?.target_price ? String(res.target_price) : ''} />
              {f.price !== '' && <button type="button" className="btn ghost sm" onClick={() => set('price')('')}><RotateCcw size={14} />Đặt lại</button>}
            </div>
          </Field>
          {me.shop && f.category !== me.shop.category && f.category && (
            <small className="muted">Ngành hàng chính của shop là {me.shop.category}. <Link to="/onboarding">Đổi trong thông tin shop</Link></small>
          )}
        </section>

        <div>
          {!f.category && <section className="panel"><Empty title="Chọn ngành hàng để bắt đầu">Mỗi ngành có mức phí cố định khác nhau nên cần biết ngành trước khi tính.</Empty></section>}
          {error && <Alert kind="bad">{error}</Alert>}
          {sim && (
            <section className="panel">
              <div className="kpis">
                <div className="kpi"><small>Giá hòa vốn</small><div className="v">{vnd(res.breakeven_price)}</div><small>{+f.return_rate > 0 ? 'Đã tính hoàn đơn; thấp hơn là lỗ' : 'Bán thấp hơn là lỗ'}</small></div>
                <div className="kpi"><small>Giá đề xuất</small><div className="v">{res.target_price === null ? '—' : <span className="mark">{vnd(res.target_price)}</span>}</div><small>{res.target_price === null ? `Không đạt được biên ${f.margin}% với mức phí này` : `Đạt biên ${f.margin}% sau hoàn đơn`}</small></div>
                <div className="kpi"><small>Đang xét giá</small><div className="v">{vnd(sim.price)}</div><small>{f.price === '' ? 'Bằng giá đề xuất' : 'Giá bạn nhập'}</small></div>
              </div>

              <div className="row between" style={{ marginBottom: 12 }}>
                <h2>Một đơn hàng chia thế nào</h2>
                <span className={`badge ${st.cls}`}><i className="dot" />{st.label}</span>
              </div>
              <FlowBar sim={sim} />

              <div className="kpis" style={{ marginTop: 20, borderTop: '1px solid var(--line-2)', paddingTop: 18, borderBottom: 0, marginBottom: 0, paddingBottom: 0 }}>
                <div className="kpi"><small>Lợi nhuận / đơn</small><div className="v" style={{ color: sim.profit_per_order < 0 ? 'var(--bad)' : undefined }}>{vnd(sim.profit_per_order)}</div></div>
                <div className="kpi"><small>Biên lợi nhuận</small><div className="v">{pct(sim.margin)}</div></div>
                <div className="kpi"><small>Kỳ vọng sau hoàn đơn</small><div className="v">{vnd(sim.expected_profit)}</div><small>{pct(sim.expected_margin)} trên giá bán</small></div>
              </div>

              {sim.status === 'red' && <div style={{ marginTop: 16 }}><Alert kind="bad">Với mức giá này mỗi đơn bán ra đang lỗ. Hãy tăng giá tối thiểu lên {vnd(res.breakeven_price)} hoặc giảm voucher, ship.</Alert></div>}
              {sim.status === 'yellow' && <div style={{ marginTop: 16 }}><Alert kind="warn">Có lời nhưng thấp hơn biên {f.margin}% bạn mong muốn. Một đợt voucher hoặc vài đơn hoàn có thể xóa hết lợi nhuận.</Alert></div>}

              <div className="row between" style={{ marginTop: 20 }}>
                <small className="muted">Bảng phí áp dụng từ {res.fee_effective_date}{res.fbs && ` · FBS mỗi đơn: xử lý ${vnd(res.fbs.fulfillment)}, lưu kho ${vnd(res.fbs.storage + res.fbs.long_term)}, nhập kho ${vnd(res.fbs.inbound)}`}</small>
                <button className="btn ghost" onClick={save}><BookmarkPlus size={16} />Lưu kịch bản</button>
              </div>
            </section>
          )}
        </div>
      </div>

      <section className="panel">
        <div className="panel-head"><h2>Kịch bản đã lưu</h2></div>
        {saved.length === 0 ? <Empty title="Chưa có kịch bản nào">Bấm “Lưu kịch bản” sau khi tính để so sánh các mức giá sau này.</Empty> : (
          <div>
            {saved.map((s) => (
              <div className="hist" key={s.id}>
                <div>
                  <b>{s.title}</b><br />
                  <small className="muted">Lãi {vnd(s.payload.summary.profit)} / đơn · {new Date(s.created_at + 'Z').toLocaleDateString('vi-VN')}</small>
                </div>
                <div className="row" style={{ gap: 4 }}>
                  <span className={`badge ${STATUS[s.payload.summary.status].cls}`}>{STATUS[s.payload.summary.status].label}</span>
                  <button className="btn ghost sm" onClick={() => setF({ ...INIT, ...s.payload.form })}>Dùng lại</button>
                  <button className="btn danger sm" aria-label="Xóa kịch bản" onClick={() => remove(s.id)}><Trash2 size={15} /></button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </>
  )
}
