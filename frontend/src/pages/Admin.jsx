import { useCallback, useEffect, useState } from 'react'
import { Trash2 } from 'lucide-react'
import { api, pct, vnd } from '../api'
import { Alert, Field, NumberInput, PageHead, useToast } from '../ui'
import AdminFbs from './AdminFbs'

const today = () => new Date().toISOString().slice(0, 10)
const FEE0 = { category: '', commission: 8, payment: 5, freeship: 6, voucher: 3, fixed_fee: 3000, effective_date: today(), note: '' }
const KW0 = { keyword: '', severity: 'medium', reason: '' }
const SEV = { high: ['bad', 'Nặng'], medium: ['warn', 'Vừa'], low: ['neutral', 'Nhẹ'] }

export default function Admin() {
  const toast = useToast()
  const [tab, setTab] = useState('fees')
  const [fees, setFees] = useState([])
  const [kws, setKws] = useState([])
  const [fee, setFee] = useState(FEE0)
  const [kw, setKw] = useState(KW0)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    try { setFees(await api('/fees')); setKws(await api('/compliance/keywords')) }
    catch (e) { setError(e.message) }
  }, [])
  useEffect(() => { load() }, [load])

  async function act(fn, msg) {
    setError('')
    try { await fn(); toast(msg); load() } catch (e) { setError(e.message) }
  }

  const addFee = (e) => { e.preventDefault(); act(() => api('/fees', { method: 'POST', body: {
    category: fee.category.trim(), commission_rate: fee.commission / 100, payment_rate: fee.payment / 100,
    freeship_xtra_rate: fee.freeship / 100, voucher_xtra_rate: fee.voucher / 100, fixed_fee: fee.fixed_fee,
    effective_date: fee.effective_date, note: fee.note } }).then(() => setFee({ ...FEE0, effective_date: fee.effective_date })), 'Đã thêm dòng phí') }
  const addKw = (e) => { e.preventDefault(); act(() => api('/compliance/keywords', { method: 'POST', body: kw }).then(() => setKw(KW0)), 'Đã thêm từ khóa') }

  return (
    <>
      <PageHead title="Quản trị">Cấu hình bảng phí sàn, biểu phí FBS và danh sách từ khóa vi phạm. Mọi tính toán của người bán dựa trên các số liệu này.</PageHead>
      <div className="tabs" role="tablist">
        <button role="tab" aria-selected={tab === 'fees'} className={tab === 'fees' ? 'on' : ''} onClick={() => setTab('fees')}>Bảng phí sàn</button>
        <button role="tab" aria-selected={tab === 'fbs'} className={tab === 'fbs' ? 'on' : ''} onClick={() => setTab('fbs')}>Phí FBS</button>
        <button role="tab" aria-selected={tab === 'kws'} className={tab === 'kws' ? 'on' : ''} onClick={() => setTab('kws')}>Từ khóa vi phạm</button>
      </div>
      {error && <div style={{ marginBottom: 14 }}><Alert kind="bad">{error}</Alert></div>}

      {tab === 'fbs' ? <AdminFbs /> : tab === 'fees' ? (
        <>
          <Alert kind="info">Muốn đổi mức phí, hãy thêm dòng mới cùng ngành hàng với ngày hiệu lực mới. Dòng cũ được giữ làm lịch sử và hệ thống dùng dòng mới nhất đã tới hạn. Số liệu mẫu ban đầu cần đối chiếu chính sách Shopee hiện hành.</Alert>
          <section className="panel" style={{ marginTop: 18 }}>
            <div className="table-wrap">
              <table>
                <thead><tr><th>Ngành hàng</th><th className="r">Cố định</th><th className="r">Thanh toán</th><th className="r">Freeship Xtra</th><th className="r">Voucher Xtra</th><th className="r">Phí / đơn</th><th>Hiệu lực</th><th /></tr></thead>
                <tbody>
                  {fees.map((f) => (
                    <tr key={f.id}>
                      <td><b>{f.category}</b></td><td className="r">{pct(f.commission_rate)}</td><td className="r">{pct(f.payment_rate)}</td>
                      <td className="r">{pct(f.freeship_xtra_rate)}</td><td className="r">{pct(f.voucher_xtra_rate)}</td>
                      <td className="r">{vnd(f.fixed_fee)}</td><td>{f.effective_date}</td>
                      <td className="r"><button className="btn danger sm" aria-label={`Xóa dòng phí ${f.category}`}
                        onClick={() => window.confirm(`Xóa dòng phí “${f.category}” hiệu lực ${f.effective_date}?`) && act(() => api(`/fees/${f.id}`, { method: 'DELETE' }), 'Đã xóa dòng phí')}><Trash2 size={15} /></button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          <form className="panel stack" onSubmit={addFee}>
            <h2>Thêm dòng phí</h2>
            <div className="cols-2">
              <Field label="Ngành hàng"><input className="input" required value={fee.category} onChange={(e) => setFee({ ...fee, category: e.target.value })} /></Field>
              <Field label="Phí cố định"><NumberInput value={fee.commission} onChange={(v) => setFee({ ...fee, commission: v })} suffix="%" max={99} /></Field>
              <Field label="Phí thanh toán"><NumberInput value={fee.payment} onChange={(v) => setFee({ ...fee, payment: v })} suffix="%" max={99} /></Field>
              <Field label="Freeship Xtra"><NumberInput value={fee.freeship} onChange={(v) => setFee({ ...fee, freeship: v })} suffix="%" max={99} /></Field>
              <Field label="Voucher Xtra"><NumberInput value={fee.voucher} onChange={(v) => setFee({ ...fee, voucher: v })} suffix="%" max={99} /></Field>
              <Field label="Phí hạ tầng mỗi đơn"><NumberInput value={fee.fixed_fee} onChange={(v) => setFee({ ...fee, fixed_fee: v })} suffix="đ" /></Field>
              <Field label="Ngày hiệu lực"><input className="input" type="date" required value={fee.effective_date} onChange={(e) => setFee({ ...fee, effective_date: e.target.value })} /></Field>
              <Field label="Nguồn số liệu" hint="Ví dụ: chính sách phí ngày 01/12/2026"><input className="input" value={fee.note} onChange={(e) => setFee({ ...fee, note: e.target.value })} /></Field>
            </div>
            <div><button className="btn">Thêm dòng phí</button></div>
          </form>
        </>
      ) : (
        <>
          <section className="panel">
            <div className="table-wrap">
              <table>
                <thead><tr><th>Từ khóa</th><th>Mức độ</th><th>Lý do</th><th /></tr></thead>
                <tbody>
                  {kws.map((k) => (
                    <tr key={k.id}>
                      <td><b>{k.keyword}</b></td><td><span className={`badge ${SEV[k.severity][0]}`}>{SEV[k.severity][1]}</span></td><td>{k.reason}</td>
                      <td className="r"><button className="btn danger sm" aria-label={`Xóa từ khóa ${k.keyword}`} onClick={() => act(() => api(`/compliance/keywords/${k.id}`, { method: 'DELETE' }), 'Đã xóa từ khóa')}><Trash2 size={15} /></button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          <form className="panel stack" onSubmit={addKw}>
            <h2>Thêm từ khóa</h2>
            <div className="cols-2">
              <Field label="Từ khóa"><input className="input" required value={kw.keyword} onChange={(e) => setKw({ ...kw, keyword: e.target.value })} /></Field>
              <Field label="Mức độ">
                <select className="select" value={kw.severity} onChange={(e) => setKw({ ...kw, severity: e.target.value })}>
                  <option value="low">Nhẹ</option><option value="medium">Vừa</option><option value="high">Nặng</option>
                </select>
              </Field>
              <Field label="Lý do"><input className="input" value={kw.reason} onChange={(e) => setKw({ ...kw, reason: e.target.value })} /></Field>
            </div>
            <div><button className="btn">Thêm từ khóa</button></div>
          </form>
        </>
      )}
    </>
  )
}
