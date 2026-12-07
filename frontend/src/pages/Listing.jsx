import { useCallback, useEffect, useState } from 'react'
import { BookmarkPlus, Copy, Trash2 } from 'lucide-react'
import { api } from '../api'
import { Alert, Empty, Field, PageHead, copyText, useToast } from '../ui'

const EMPTY = { brand: '', product_type: '', feature: '', material: '', spec: '', audience: '', origin: '', selling_points: '', usage: '' }
const SEV = { high: ['bad', 'Nặng'], medium: ['warn', 'Vừa'], low: ['neutral', 'Nhẹ'] }

export default function Listing() {
  const toast = useToast()
  const [f, setF] = useState(EMPTY)
  const [res, setRes] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [saved, setSaved] = useState([])
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })

  const loadSaved = useCallback(() => api('/history?kind=listing').then(setSaved).catch(() => {}), [])
  useEffect(() => { loadSaved() }, [loadSaved])

  async function submit(e) {
    e.preventDefault()
    setError(''); setBusy(true)
    try { setRes(await api('/listing/optimize', { method: 'POST', body: f })) }
    catch (err) { setError(err.message); setRes(null) }
    finally { setBusy(false) }
  }

  async function save() {
    await api('/history', { method: 'POST', body: { kind: 'listing', title: res.title.title, payload: { form: f, result: res, issues: res.issues.length } } })
    toast('Đã lưu niêm yết'); loadSaved()
  }
  async function remove(id) { await api(`/history/${id}`, { method: 'DELETE' }); loadSaved() }
  function reuse(item) { setF(item.payload.form); setRes(item.payload.result); window.scrollTo({ top: 0, behavior: 'smooth' }) }

  return (
    <>
      <PageHead title="Niêm yết sản phẩm">
        Điền thông tin thô của sản phẩm. Hệ thống ghép thành tên theo công thức Thương hiệu, Loại, Đặc điểm, Chất liệu, Quy cách, Đối tượng và kiểm tra từ khóa dễ bị sàn gỡ.
      </PageHead>

      <div className="grid-2">
        <form className="panel stack" onSubmit={submit}>
          <Field label="Loại sản phẩm" hint="Bắt buộc. Gọi đúng tên người mua sẽ gõ tìm"><input className="input" required value={f.product_type} onChange={set('product_type')} placeholder="Miếng rửa mặt" /></Field>
          <div className="cols-2">
            <Field label="Thương hiệu"><input className="input" value={f.brand} onChange={set('brand')} placeholder="Under Bro" /></Field>
            <Field label="Đặc điểm nổi bật"><input className="input" value={f.feature} onChange={set('feature')} placeholder="silicone mềm massage" /></Field>
            <Field label="Chất liệu"><input className="input" value={f.material} onChange={set('material')} /></Field>
            <Field label="Quy cách, kích thước, màu"><input className="input" value={f.spec} onChange={set('spec')} /></Field>
            <Field label="Đối tượng hoặc công dụng"><input className="input" value={f.audience} onChange={set('audience')} /></Field>
            <Field label="Xuất xứ"><input className="input" value={f.origin} onChange={set('origin')} /></Field>
          </div>
          <Field label="Điểm nổi bật" hint="Mỗi ý một dòng"><textarea className="textarea" rows={3} value={f.selling_points} onChange={set('selling_points')} /></Field>
          <Field label="Hướng dẫn sử dụng" hint="Mỗi ý một dòng"><textarea className="textarea" rows={3} value={f.usage} onChange={set('usage')} /></Field>
          {error && <Alert kind="bad">{error}</Alert>}
          <div className="row">
            <button className="btn" disabled={busy}>{busy ? 'Đang tạo…' : 'Tạo niêm yết'}</button>
            <button type="button" className="btn ghost" onClick={() => { setF(EMPTY); setRes(null) }}>Xóa trắng</button>
          </div>
        </form>

        <div>
          {!res ? (
            <section className="panel"><Empty title="Kết quả sẽ hiện ở đây">Điền ít nhất loại sản phẩm rồi bấm “Tạo niêm yết”.</Empty></section>
          ) : (
            <section className="panel stack" style={{ gap: 22 }}>
              <div>
                <div className="panel-head" style={{ marginBottom: 8 }}>
                  <h2>Tên sản phẩm</h2>
                  <small className={res.title.length > 100 ? '' : 'muted'}>{res.title.length}/120 ký tự{res.title.truncated ? ' · đã cắt bớt' : ''}</small>
                </div>
                <p style={{ fontSize: '1.15rem', fontWeight: 650, lineHeight: 1.35 }}><span className="mark">{res.title.title}</span></p>
                <div className="row" style={{ marginTop: 10 }}>
                  <button className="btn ghost sm" onClick={() => copyText(res.title.title, toast)}><Copy size={14} />Sao chép tên</button>
                </div>
              </div>

              <div>
                <h2 style={{ marginBottom: 10 }}>Kiểm tra vi phạm</h2>
                {res.issues.length === 0 ? (
                  <Alert kind="ok">Không thấy từ khóa vi phạm trong danh sách hiện có. Danh sách này không thay thế việc kiểm duyệt của Shopee.</Alert>
                ) : (
                  <div className="stack" style={{ gap: 8 }}>
                    {res.issues.map((i, k) => (
                      <Alert key={k} kind={i.severity === 'high' ? 'bad' : 'warn'}>
                        <b>“{i.keyword}”</b> ({SEV[i.severity][1]}): {i.reason}
                      </Alert>
                    ))}
                    <small className="muted">Sửa các từ trên trong ô nhập rồi tạo lại.</small>
                  </div>
                )}
              </div>

              <div>
                <h2 style={{ marginBottom: 4 }}>Từ khóa gợi ý</h2>
                <small className="muted" style={{ display: 'block', marginBottom: 10 }}>Bấm để sao chép. Đây là gợi ý từ quy tắc ghép từ, chưa dựa trên dữ liệu tìm kiếm thật.</small>
                <div className="chips">
                  {res.keywords.map((k) => <button key={k} className="chip" onClick={() => copyText(k, toast)}>{k}</button>)}
                </div>
              </div>

              <div>
                <div className="panel-head" style={{ marginBottom: 8 }}>
                  <h2>Mô tả</h2>
                  <button className="btn ghost sm" onClick={() => copyText(res.description, toast)}><Copy size={14} />Sao chép mô tả</button>
                </div>
                <pre className="pre">{res.description}</pre>
              </div>

              <div><button className="btn" onClick={save}><BookmarkPlus size={16} />Lưu niêm yết</button></div>
            </section>
          )}
        </div>
      </div>

      <section className="panel">
        <div className="panel-head"><h2>Niêm yết đã lưu</h2></div>
        {saved.length === 0 ? <Empty title="Chưa lưu niêm yết nào">Bản bạn lưu sẽ nằm ở đây để mở lại và chỉnh sửa.</Empty> : saved.map((s) => (
          <div className="hist" key={s.id}>
            <div><b>{s.title}</b><br /><small className="muted">{new Date(s.created_at + 'Z').toLocaleDateString('vi-VN')}</small></div>
            <div className="row" style={{ gap: 4 }}>
              <span className={`badge ${s.payload.issues === 0 ? 'ok' : 'warn'}`}>{s.payload.issues === 0 ? 'Không vi phạm' : `${s.payload.issues} cảnh báo`}</span>
              <button className="btn ghost sm" onClick={() => reuse(s)}>Mở lại</button>
              <button className="btn danger sm" aria-label="Xóa niêm yết" onClick={() => remove(s.id)}><Trash2 size={15} /></button>
            </div>
          </div>
        ))}
      </section>
    </>
  )
}
