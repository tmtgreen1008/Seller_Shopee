import { useCallback, useEffect, useState } from 'react'
import { Pencil, Plus, Trash2 } from 'lucide-react'
import { api, vnd } from '../api'
import { Alert, Empty, Field, NumberInput, PageHead, useToast } from '../ui'

const EMPTY = { sku: '', name: '', cost: 0, price: 0, weight_g: 0, length_cm: 0, width_cm: 0, height_cm: 0, stock_fbs: 0 }

export default function Products() {
  const toast = useToast()
  const [items, setItems] = useState([])
  const [form, setForm] = useState(null) // null = đóng; {id?...}
  const [error, setError] = useState('')
  const set = (k) => (v) => setForm((f) => ({ ...f, [k]: v }))

  const load = useCallback(() => api('/products').then(setItems).catch((e) => setError(e.message)), [])
  useEffect(() => { load() }, [load])

  async function save(e) {
    e.preventDefault()
    setError('')
    const { id, ...body } = form
    for (const k of Object.keys(EMPTY)) if (body[k] === '') body[k] = 0
    try {
      await api(id ? `/products/${id}` : '/products', { method: id ? 'PUT' : 'POST', body })
      toast(id ? 'Đã cập nhật sản phẩm' : 'Đã thêm sản phẩm')
      setForm(null); load()
    } catch (err) { setError(err.message) }
  }

  async function remove(p) {
    if (!window.confirm(`Xóa sản phẩm “${p.name}” (${p.sku}) khỏi danh mục?`)) return
    await api(`/products/${p.id}`, { method: 'DELETE' }); toast('Đã xóa sản phẩm'); load()
  }

  const missingDims = (p) => !p.weight_g || !p.length_cm || !p.width_cm || !p.height_cm

  return (
    <>
      <PageHead title="Sản phẩm">
        Danh mục hàng của shop. SKU cần trùng với cột tên sản phẩm hoặc SKU trong file đơn hàng để hệ thống ghép đúng. Khối lượng và kích thước dùng để tính phí FBS.
      </PageHead>

      {error && !form && <div style={{ marginBottom: 14 }}><Alert kind="bad">{error}</Alert></div>}

      {form && (
        <form className="panel stack" onSubmit={save} style={{ marginBottom: 18 }}>
          <h2>{form.id ? 'Sửa sản phẩm' : 'Thêm sản phẩm'}</h2>
          <div className="cols-2">
            <Field label="SKU" hint="Trùng với file đơn hàng"><input className="input" required value={form.sku} onChange={(e) => set('sku')(e.target.value)} /></Field>
            <Field label="Tên sản phẩm"><input className="input" required value={form.name} onChange={(e) => set('name')(e.target.value)} /></Field>
            <Field label="Giá vốn"><NumberInput value={form.cost} onChange={set('cost')} suffix="đ" /></Field>
            <Field label="Giá bán"><NumberInput value={form.price} onChange={set('price')} suffix="đ" /></Field>
            <Field label="Khối lượng đóng gói"><NumberInput value={form.weight_g} onChange={set('weight_g')} suffix="g" /></Field>
            <Field label="Tồn trong kho FBS" hint="Để 0 nếu chưa gửi kho"><NumberInput value={form.stock_fbs} onChange={set('stock_fbs')} /></Field>
            <Field label="Dài"><NumberInput value={form.length_cm} onChange={set('length_cm')} suffix="cm" /></Field>
            <Field label="Rộng"><NumberInput value={form.width_cm} onChange={set('width_cm')} suffix="cm" /></Field>
            <Field label="Cao"><NumberInput value={form.height_cm} onChange={set('height_cm')} suffix="cm" /></Field>
          </div>
          {error && <Alert kind="bad">{error}</Alert>}
          <div className="row">
            <button className="btn">{form.id ? 'Lưu thay đổi' : 'Thêm sản phẩm'}</button>
            <button type="button" className="btn ghost" onClick={() => { setForm(null); setError('') }}>Hủy</button>
          </div>
        </form>
      )}

      <section className="panel">
        <div className="panel-head">
          <h2>{items.length} sản phẩm</h2>
          {!form && <button className="btn" onClick={() => setForm({ ...EMPTY })}><Plus size={16} />Thêm sản phẩm</button>}
        </div>
        {items.length === 0 ? (
          <Empty title="Danh mục còn trống">Thêm sản phẩm để tính phí FBS chính xác và ghép với dữ liệu đơn hàng.</Empty>
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>SKU</th><th>Tên</th><th className="r">Giá vốn</th><th className="r">Giá bán</th><th className="r">Khối lượng</th><th>Kích thước (cm)</th><th className="r">Tồn FBS</th><th /></tr></thead>
              <tbody>
                {items.map((p) => (
                  <tr key={p.id}>
                    <td><b>{p.sku}</b></td><td className="wrap">{p.name}</td>
                    <td className="r">{vnd(p.cost)}</td><td className="r">{p.price ? vnd(p.price) : '–'}</td>
                    <td className="r">{p.weight_g ? `${p.weight_g} g` : '–'}</td>
                    <td>{missingDims(p) ? <span className="badge warn">Thiếu thông số</span> : `${p.length_cm} × ${p.width_cm} × ${p.height_cm}`}</td>
                    <td className="r">{p.stock_fbs}</td>
                    <td className="r">
                      <button className="btn ghost sm" aria-label={`Sửa ${p.name}`} onClick={() => { setForm({ ...p }); window.scrollTo({ top: 0, behavior: 'smooth' }) }}><Pencil size={14} /></button>
                      <button className="btn danger sm" aria-label={`Xóa ${p.name}`} onClick={() => remove(p)}><Trash2 size={15} /></button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  )
}
