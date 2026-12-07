import { useCallback, useEffect, useState } from 'react'
import { Plus, Trash2, X } from 'lucide-react'
import { api, fmtDate, vnd } from '../api'
import { Alert, Empty, Field, NumberInput, useToast } from '../ui'

const today = () => new Date().toISOString().slice(0, 10)
const blank = (prev) => prev ? {
  ...prev, tiers: prev.tiers.map((t) => ({ ...t })), effective_date: today(), note: '',
} : {
  tiers: [{ max_weight_g: 500, fee: 8000 }], extra_per_500g: 2000, storage_per_m3_day: 5000,
  long_term_after_days: 90, long_term_per_m3_day: 15000, inbound_per_unit: 500, effective_date: today(), note: '',
}

export default function AdminFbs() {
  const toast = useToast()
  const [list, setList] = useState([])
  const [form, setForm] = useState(null)
  const [error, setError] = useState('')
  const set = (k) => (v) => setForm((f) => ({ ...f, [k]: v }))
  const setTier = (i, k) => (v) => setForm((f) => ({ ...f, tiers: f.tiers.map((t, j) => (j === i ? { ...t, [k]: v } : t)) }))

  const load = useCallback(() => api('/fbs/configs').then(setList).catch((e) => setError(e.message)), [])
  useEffect(() => { load() }, [load])

  async function save(e) {
    e.preventDefault()
    setError('')
    const n = (v) => (v === '' ? 0 : +v)
    const body = { ...form, tiers: form.tiers.map((t) => ({ max_weight_g: n(t.max_weight_g), fee: n(t.fee) })),
      extra_per_500g: n(form.extra_per_500g), storage_per_m3_day: n(form.storage_per_m3_day),
      long_term_after_days: n(form.long_term_after_days), long_term_per_m3_day: n(form.long_term_per_m3_day), inbound_per_unit: n(form.inbound_per_unit) }
    if (body.tiers.some((t) => !(t.max_weight_g > 0))) return setError('Mỗi bậc cần khối lượng tối đa lớn hơn 0.')
    try { await api('/fbs/configs', { method: 'POST', body }); toast('Đã thêm biểu phí FBS'); setForm(null); load() }
    catch (err) { setError(err.message) }
  }

  async function remove(c) {
    if (!window.confirm(`Xóa biểu phí FBS hiệu lực ${fmtDate(c.effective_date)}? Nội dung vẫn được ghi trong Nhật ký.`)) return
    try { await api(`/fbs/configs/${c.id}`, { method: 'DELETE' }); toast('Đã xóa biểu phí'); load() }
    catch (err) { setError(err.message) }
  }

  const activeId = list.find((c) => c.effective_date <= today())?.id

  return (
    <>
      <Alert kind="info">Mỗi lần đổi phí FBS, hãy thêm phiên bản mới với ngày hiệu lực mới. Hệ thống dùng phiên bản mới nhất đã tới hạn. Biểu phí mẫu ban đầu cần đối chiếu chính sách FBS hiện hành.</Alert>
      {error && <div style={{ marginTop: 14 }}><Alert kind="bad">{error}</Alert></div>}

      {form && (
        <form className="panel stack" onSubmit={save} style={{ marginTop: 18 }}>
          <h2>Phiên bản biểu phí mới</h2>
          <div>
            <h3 style={{ marginBottom: 8 }}>Phí xử lý mỗi đơn theo khối lượng</h3>
            <div className="stack" style={{ gap: 8 }}>
              {form.tiers.map((t, i) => (
                <div className="row" key={i} style={{ flexWrap: 'nowrap' }}>
                  <span className="muted" style={{ width: 70 }}>Đến</span>
                  <NumberInput value={t.max_weight_g} onChange={setTier(i, 'max_weight_g')} suffix="g" aria-label={`Bậc ${i + 1}: khối lượng tối đa`} />
                  <NumberInput value={t.fee} onChange={setTier(i, 'fee')} suffix="đ" aria-label={`Bậc ${i + 1}: phí`} />
                  <button type="button" className="btn danger sm" aria-label={`Bỏ bậc ${i + 1}`} disabled={form.tiers.length === 1}
                    onClick={() => setForm((f) => ({ ...f, tiers: f.tiers.filter((_, j) => j !== i) }))}><X size={15} /></button>
                </div>
              ))}
            </div>
            <button type="button" className="btn ghost sm" style={{ marginTop: 8 }}
              onClick={() => setForm((f) => ({ ...f, tiers: [...f.tiers, { max_weight_g: (+f.tiers.at(-1)?.max_weight_g || 0) + 500, fee: +f.tiers.at(-1)?.fee || 0 }] }))}>
              <Plus size={14} />Thêm bậc</button>
          </div>
          <div className="cols-2">
            <Field label="Vượt bậc cuối, mỗi 500g thêm"><NumberInput value={form.extra_per_500g} onChange={set('extra_per_500g')} suffix="đ" /></Field>
            <Field label="Phí nhập kho mỗi đơn vị"><NumberInput value={form.inbound_per_unit} onChange={set('inbound_per_unit')} suffix="đ" /></Field>
            <Field label="Phí lưu kho" hint="Đồng trên mỗi m³ mỗi ngày"><NumberInput value={form.storage_per_m3_day} onChange={set('storage_per_m3_day')} suffix="đ" /></Field>
            <Field label="Tính lưu kho dài hạn sau"><NumberInput value={form.long_term_after_days} onChange={set('long_term_after_days')} suffix="ngày" min={1} /></Field>
            <Field label="Phí lưu kho dài hạn" hint="Cộng thêm, đồng/m³/ngày"><NumberInput value={form.long_term_per_m3_day} onChange={set('long_term_per_m3_day')} suffix="đ" /></Field>
            <Field label="Ngày hiệu lực"><input className="input" type="date" required value={form.effective_date} onChange={(e) => set('effective_date')(e.target.value)} /></Field>
          </div>
          <Field label="Nguồn số liệu"><input className="input" value={form.note} onChange={(e) => set('note')(e.target.value)} /></Field>
          <div className="row"><button className="btn">Lưu biểu phí</button><button type="button" className="btn ghost" onClick={() => setForm(null)}>Hủy</button></div>
        </form>
      )}

      <section className="panel" style={{ marginTop: 18 }}>
        <div className="panel-head">
          <h2>Các phiên bản</h2>
          {!form && <button className="btn" onClick={() => setForm(blank(list[0]))}><Plus size={16} />Phiên bản mới</button>}
        </div>
        {list.length === 0 ? <Empty title="Chưa có biểu phí FBS">Người bán chưa thể tính phí FBS cho tới khi có ít nhất một phiên bản.</Empty> : list.map((c) => (
          <div className="hist" key={c.id} style={{ alignItems: 'flex-start' }}>
            <div>
              <b>Hiệu lực từ {fmtDate(c.effective_date)}</b>{c.id === activeId && <span className="badge ok" style={{ marginLeft: 8 }}>Đang áp dụng</span>}{c.effective_date > today() && <span className="badge warn" style={{ marginLeft: 8 }}>Sắp áp dụng</span>}
              <div className="muted-2" style={{ fontSize: '.88rem', marginTop: 4 }}>
                Xử lý: {c.tiers.map((t) => `≤${t.max_weight_g}g ${vnd(t.fee)}`).join(', ')}; thêm {vnd(c.extra_per_500g)}/500g.
                Lưu kho {vnd(c.storage_per_m3_day)}/m³/ngày, sau {c.long_term_after_days} ngày thêm {vnd(c.long_term_per_m3_day)}. Nhập kho {vnd(c.inbound_per_unit)}/đơn vị.
              </div>
              {c.note && <small className="muted">{c.note}</small>}
            </div>
            <button className="btn danger sm" aria-label={`Xóa biểu phí hiệu lực ${fmtDate(c.effective_date)}`} onClick={() => remove(c)}><Trash2 size={15} /></button>
          </div>
        ))}
      </section>
    </>
  )
}
