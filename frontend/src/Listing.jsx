import { useState } from 'react'

const API = 'http://127.0.0.1:8000/api'
const SEV = { high: '#dc2626', medium: '#ca8a04', low: '#6b7280' }
const EMPTY = { brand: '', product_type: '', feature: '', material: '', spec: '', audience: '', origin: '', selling_points: '', usage: '' }

export default function Listing({ token }) {
  const [form, setForm] = useState(EMPTY)
  const [res, setRes] = useState(null)
  const [error, setError] = useState('')

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })
  const field = (k, label, ph = '') => (
    <label>{label}<input value={form[k]} onChange={set(k)} placeholder={ph} /></label>
  )

  async function submit(e) {
    e.preventDefault()
    setError('')
    const r = await fetch(`${API}/listing/optimize`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify(form),
    })
    const d = await r.json()
    if (!r.ok) { setRes(null); return setError(typeof d.detail === 'string' ? d.detail : 'Vui lòng nhập Loại sản phẩm') }
    setRes(d)
  }

  const copy = (text) => navigator.clipboard.writeText(text)

  return (
    <>
      <h1>Chuẩn hóa niêm yết & SEO</h1>
      <form onSubmit={submit}>
        {field('brand', 'Thương hiệu', 'VD: Under Bro')}
        {field('product_type', 'Loại sản phẩm (bắt buộc)', 'VD: Miếng rửa mặt')}
        {field('feature', 'Đặc điểm nổi bật', 'VD: silicone mềm massage')}
        {field('material', 'Chất liệu')}
        {field('spec', 'Quy cách / kích thước / màu')}
        {field('audience', 'Đối tượng / công dụng')}
        {field('origin', 'Xuất xứ')}
        <label>Điểm nổi bật (mỗi ý một dòng)
          <textarea rows="3" value={form.selling_points} onChange={set('selling_points')} />
        </label>
        <label>Hướng dẫn sử dụng (mỗi ý một dòng)
          <textarea rows="3" value={form.usage} onChange={set('usage')} />
        </label>
        <button>Tạo niêm yết</button>
      </form>
      {error && <p className="err">{error}</p>}

      {res && (
        <section>
          <h3>Tên sản phẩm <small>({res.title.length}/120 ký tự{res.title.truncated ? ', đã cắt bớt' : ''})</small></h3>
          <p><b>{res.title.title}</b> <button onClick={() => copy(res.title.title)}>Copy</button></p>

          <h3>Cảnh báo vi phạm</h3>
          {res.issues.length === 0 ? (
            <p style={{ color: '#16a34a' }}>● Không phát hiện từ khóa vi phạm (dựa trên danh sách hiện có)</p>
          ) : (
            <ul>
              {res.issues.map((i, k) => (
                <li key={k} style={{ color: SEV[i.severity] }}><b>{i.keyword}</b>: {i.reason}</li>
              ))}
            </ul>
          )}

          <h3>Từ khóa gợi ý</h3>
          <p>{res.keywords.join(' · ')}</p>

          <h3>Mô tả <button onClick={() => copy(res.description)}>Copy</button></h3>
          <pre>{res.description}</pre>
        </section>
      )}
    </>
  )
}
