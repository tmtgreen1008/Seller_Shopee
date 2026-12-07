import { useCallback, useEffect, useMemo, useState } from 'react'
import { Check, Pencil, Search, Trash2, X } from 'lucide-react'
import { api, fmtDate, fmtDateTime, pct, vnd } from '../api'
import { useAuth } from '../auth'
import { Alert, Empty, Field, NumberInput, PageHead, useToast } from '../ui'
import AdminFbs from './AdminFbs'

const today = () => new Date().toISOString().slice(0, 10)
const SEV = { high: ['bad', 'Nặng'], medium: ['warn', 'Vừa'], low: ['neutral', 'Nhẹ'] }

/* ---------- Tổng quan ---------- */
function Overview() {
  const [s, setS] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => { api('/admin/stats').then(setS).catch((e) => setError(e.message)) }, [])
  if (error) return <Alert kind="bad">{error}</Alert>
  if (!s) return null
  const max = Math.max(...s.shops_by_category.map((c) => c.count), 1)
  const tiles = [
    ['Người bán', s.sellers, s.locked ? `${s.locked} tài khoản đang khóa` : `${s.admins} quản trị viên`],
    ['Shop đã thiết lập', s.shops, `${s.fbs_shops} shop dùng FBS`],
    ['Sản phẩm trong danh mục', s.products, 'Do người bán khai báo'],
    ['Kịch bản giá đã lưu', s.saved_pricing, `${s.saved_listing} niêm yết đã lưu`],
    ['Ngành hàng có bảng phí', s.categories, `${s.keywords} từ khóa vi phạm`],
  ]
  return (
    <>
      <section className="panel">
        <div className="kpis" style={{ border: 0, margin: 0, padding: 0 }}>
          {tiles.map(([label, v, sub]) => (
            <div className="kpi" key={label}><small>{label}</small><div className="v">{v.toLocaleString('vi-VN')}</div><small>{sub}</small></div>
          ))}
        </div>
      </section>
      <section className="panel">
        <div className="panel-head"><h2>Shop theo ngành hàng</h2></div>
        {s.shops_by_category.length === 0 ? <Empty title="Chưa có shop nào">Số liệu sẽ hiện khi người bán thiết lập shop.</Empty> : (
          <div className="bars">
            {s.shops_by_category.map((c) => (
              <div className="bar-row" key={c.category} style={{ gridTemplateColumns: '200px 1fr 40px' }}>
                <span>{c.category}</span><div><div className="bar" style={{ width: `${c.count / max * 100}%` }} /></div><span className="num">{c.count}</span>
              </div>
            ))}
          </div>
        )}
      </section>
    </>
  )
}

/* ---------- Bảng phí sàn ---------- */
const FEE0 = { category: '', commission: 8, payment: 5, freeship: 6, voucher: 3, fixed_fee: 3000, effective_date: today(), note: '' }
const STATE = { active: ['ok', 'Đang áp dụng'], upcoming: ['warn', 'Sắp áp dụng'], history: ['neutral', 'Lịch sử'] }

function Fees() {
  const toast = useToast()
  const [fees, setFees] = useState([])
  const [fee, setFee] = useState(FEE0)
  const [showHistory, setShowHistory] = useState(false)
  const [error, setError] = useState('')
  const load = useCallback(() => api('/fees').then(setFees).catch((e) => setError(e.message)), [])
  useEffect(() => { load() }, [load])

  const cats = useMemo(() => [...new Set(fees.map((f) => f.category))], [fees])
  const nHistory = fees.filter((f) => f.state === 'history').length
  const rows = showHistory ? fees : fees.filter((f) => f.state !== 'history')
  const typed = fee.category.trim().replace(/\s+/g, ' ')
  const isNewCat = typed && !cats.includes(typed)

  async function add(e) {
    e.preventDefault(); setError('')
    const n = (v) => (v === '' ? 0 : +v)
    try {
      await api('/fees', { method: 'POST', body: {
        category: typed, commission_rate: n(fee.commission) / 100, payment_rate: n(fee.payment) / 100,
        freeship_xtra_rate: n(fee.freeship) / 100, voucher_xtra_rate: n(fee.voucher) / 100, fixed_fee: n(fee.fixed_fee),
        effective_date: fee.effective_date, note: fee.note } })
      toast('Đã thêm dòng phí'); setFee({ ...FEE0, effective_date: fee.effective_date }); load()
    } catch (err) { setError(err.message) }
  }
  async function remove(f) {
    const warn = f.state === 'active' ? '\nĐây là dòng đang áp dụng: sau khi xóa, hệ thống quay về dòng cũ hơn của ngành này, hoặc ngành sẽ không còn phí.' : ''
    if (!window.confirm(`Xóa dòng phí “${f.category}” hiệu lực ${fmtDate(f.effective_date)}?${warn}\nNội dung dòng bị xóa vẫn được ghi trong Nhật ký.`)) return
    try { await api(`/fees/${f.id}`, { method: 'DELETE' }); toast('Đã xóa dòng phí'); load() } catch (err) { setError(err.message) }
  }
  // Điền sẵn mức phí hiện hành khi chọn một ngành đã có
  function onCategory(v) {
    const cur = fees.find((f) => f.category === v.trim() && f.state === 'active')
    setFee(cur ? { ...fee, category: v, commission: +(cur.commission_rate * 100).toFixed(2), payment: +(cur.payment_rate * 100).toFixed(2),
      freeship: +(cur.freeship_xtra_rate * 100).toFixed(2), voucher: +(cur.voucher_xtra_rate * 100).toFixed(2), fixed_fee: cur.fixed_fee } : { ...fee, category: v })
  }

  return (
    <>
      <Alert kind="info">Muốn đổi mức phí, hãy thêm dòng mới cùng ngành hàng với ngày hiệu lực mới thay vì xóa dòng cũ. Hệ thống dùng dòng mới nhất đã tới hạn của mỗi ngành. Số liệu mẫu ban đầu cần đối chiếu chính sách Shopee hiện hành.</Alert>
      {error && <div style={{ marginTop: 14 }}><Alert kind="bad">{error}</Alert></div>}
      <section className="panel" style={{ marginTop: 18 }}>
        <div className="panel-head">
          <h2>{cats.length} ngành hàng</h2>
          {nHistory > 0 && <label className="row" style={{ gap: 8, cursor: 'pointer' }}><input type="checkbox" checked={showHistory} onChange={(e) => setShowHistory(e.target.checked)} />Hiện {nHistory} dòng lịch sử</label>}
        </div>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Ngành hàng</th><th>Trạng thái</th><th className="r">Cố định</th><th className="r">Thanh toán</th><th className="r">Freeship Xtra</th><th className="r">Voucher Xtra</th><th className="r">Phí / đơn</th><th>Hiệu lực từ</th><th className="act" /></tr></thead>
            <tbody>
              {rows.map((f) => (
                <tr key={f.id} style={f.state === 'history' ? { color: 'var(--ink-3)' } : undefined}>
                  <td className="wrap"><b>{f.category}</b>{f.note && <><br /><small className="muted">{f.note}</small></>}</td>
                  <td><span className={`badge ${STATE[f.state][0]}`}>{STATE[f.state][1]}</span></td>
                  <td className="r">{pct(f.commission_rate)}</td><td className="r">{pct(f.payment_rate)}</td>
                  <td className="r">{pct(f.freeship_xtra_rate)}</td><td className="r">{pct(f.voucher_xtra_rate)}</td>
                  <td className="r">{vnd(f.fixed_fee)}</td><td>{fmtDate(f.effective_date)}</td>
                  <td className="act"><button className="btn danger sm" aria-label={`Xóa dòng phí ${f.category} hiệu lực ${fmtDate(f.effective_date)}`} onClick={() => remove(f)}><Trash2 size={15} /></button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <form className="panel stack" onSubmit={add}>
        <h2>Thêm dòng phí</h2>
        <div className="cols-2">
          <Field label="Ngành hàng" hint={isNewCat ? 'Ngành mới: sẽ xuất hiện trong danh sách chọn của người bán' : 'Chọn ngành có sẵn hoặc gõ tên ngành mới'}>
            <input className="input" required list="fee-cats" value={fee.category} onChange={(e) => onCategory(e.target.value)} />
            <datalist id="fee-cats">{cats.map((c) => <option key={c} value={c} />)}</datalist>
          </Field>
          <Field label="Ngày hiệu lực"><input className="input" type="date" required value={fee.effective_date} onChange={(e) => setFee({ ...fee, effective_date: e.target.value })} /></Field>
          <Field label="Phí cố định"><NumberInput value={fee.commission} onChange={(v) => setFee({ ...fee, commission: v })} suffix="%" max={99} /></Field>
          <Field label="Phí thanh toán"><NumberInput value={fee.payment} onChange={(v) => setFee({ ...fee, payment: v })} suffix="%" max={99} /></Field>
          <Field label="Freeship Xtra"><NumberInput value={fee.freeship} onChange={(v) => setFee({ ...fee, freeship: v })} suffix="%" max={99} /></Field>
          <Field label="Voucher Xtra"><NumberInput value={fee.voucher} onChange={(v) => setFee({ ...fee, voucher: v })} suffix="%" max={99} /></Field>
          <Field label="Phí hạ tầng mỗi đơn"><NumberInput value={fee.fixed_fee} onChange={(v) => setFee({ ...fee, fixed_fee: v })} suffix="đ" /></Field>
          <Field label="Nguồn số liệu" hint="Ví dụ: thông báo phí ngày 01/12/2026"><input className="input" value={fee.note} onChange={(e) => setFee({ ...fee, note: e.target.value })} /></Field>
        </div>
        <div><button className="btn">Thêm dòng phí</button></div>
      </form>
    </>
  )
}

/* ---------- Từ khóa vi phạm ---------- */
const KW0 = { keyword: '', severity: 'medium', reason: '' }
const SevSelect = ({ value, onChange }) => (
  <select className="select" value={value} onChange={(e) => onChange(e.target.value)} aria-label="Mức độ">
    <option value="low">Nhẹ</option><option value="medium">Vừa</option><option value="high">Nặng</option>
  </select>
)

function Keywords() {
  const toast = useToast()
  const [kws, setKws] = useState([])
  const [kw, setKw] = useState(KW0)
  const [q, setQ] = useState('')
  const [edit, setEdit] = useState(null)
  const [bulk, setBulk] = useState('')
  const [bulkRes, setBulkRes] = useState(null)
  const [error, setError] = useState('')
  const load = useCallback(() => api('/compliance/keywords').then(setKws).catch((e) => setError(e.message)), [])
  useEffect(() => { load() }, [load])

  const shown = kws.filter((k) => (k.keyword + ' ' + k.reason).toLowerCase().includes(q.trim().toLowerCase()))
  const run = async (fn, msg) => { setError(''); try { await fn(); if (msg) toast(msg); load() } catch (e) { setError(e.message) } }
  const add = (e) => { e.preventDefault(); run(() => api('/compliance/keywords', { method: 'POST', body: kw }).then(() => setKw(KW0)), 'Đã thêm từ khóa') }
  const save = () => run(() => api(`/compliance/keywords/${edit.id}`, { method: 'PUT', body: { keyword: edit.keyword, severity: edit.severity, reason: edit.reason } }).then(() => setEdit(null)), 'Đã cập nhật từ khóa')
  const remove = (k) => window.confirm(`Xóa từ khóa “${k.keyword}”? Hệ thống sẽ không còn cảnh báo từ này.`) && run(() => api(`/compliance/keywords/${k.id}`, { method: 'DELETE' }), 'Đã xóa từ khóa')
  const importBulk = (e) => { e.preventDefault(); run(async () => { const r = await api('/compliance/keywords/bulk', { method: 'POST', body: { text: bulk } }); setBulkRes(r); if (r.added) setBulk('') }) }

  return (
    <>
      {error && <div style={{ marginBottom: 14 }}><Alert kind="bad">{error}</Alert></div>}
      <section className="panel">
        <div className="panel-head">
          <h2>{q ? `${shown.length} / ${kws.length}` : kws.length} từ khóa</h2>
          <div className="input-suffix" style={{ width: 260 }}>
            <input className="input" placeholder="Tìm từ khóa hoặc lý do" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Tìm từ khóa" />
            <span><Search size={15} /></span>
          </div>
        </div>
        {shown.length === 0 ? <Empty title={kws.length ? 'Không có từ khóa khớp' : 'Chưa có từ khóa nào'}>{kws.length ? 'Thử từ tìm kiếm khác.' : 'Thêm từng từ hoặc nhập hàng loạt ở bên dưới.'}</Empty> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Từ khóa</th><th>Mức độ</th><th>Lý do</th><th className="act" /></tr></thead>
              <tbody>
                {shown.map((k) => edit?.id === k.id ? (
                  <tr key={k.id}>
                    <td><input className="input" value={edit.keyword} onChange={(e) => setEdit({ ...edit, keyword: e.target.value })} aria-label="Từ khóa" /></td>
                    <td><SevSelect value={edit.severity} onChange={(v) => setEdit({ ...edit, severity: v })} /></td>
                    <td><input className="input" value={edit.reason} onChange={(e) => setEdit({ ...edit, reason: e.target.value })} aria-label="Lý do" /></td>
                    <td className="act">
                      <button className="btn sm" aria-label="Lưu" onClick={save}><Check size={15} /></button>
                      <button className="btn ghost sm" aria-label="Hủy sửa" onClick={() => setEdit(null)}><X size={15} /></button>
                    </td>
                  </tr>
                ) : (
                  <tr key={k.id}>
                    <td><b>{k.keyword}</b></td><td><span className={`badge ${SEV[k.severity][0]}`}>{SEV[k.severity][1]}</span></td><td className="wrap">{k.reason}</td>
                    <td className="act">
                      <button className="btn ghost sm" aria-label={`Sửa từ khóa ${k.keyword}`} onClick={() => setEdit({ ...k })}><Pencil size={14} /></button>
                      <button className="btn danger sm" aria-label={`Xóa từ khóa ${k.keyword}`} onClick={() => remove(k)}><Trash2 size={15} /></button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <form className="panel stack" onSubmit={add}>
        <h2>Thêm từ khóa</h2>
        <div className="cols-2">
          <Field label="Từ khóa"><input className="input" required value={kw.keyword} onChange={(e) => setKw({ ...kw, keyword: e.target.value })} /></Field>
          <Field label="Mức độ"><SevSelect value={kw.severity} onChange={(v) => setKw({ ...kw, severity: v })} /></Field>
          <Field label="Lý do"><input className="input" value={kw.reason} onChange={(e) => setKw({ ...kw, reason: e.target.value })} /></Field>
        </div>
        <div><button className="btn">Thêm từ khóa</button></div>
      </form>
      <form className="panel stack" onSubmit={importBulk}>
        <div>
          <h2>Nhập hàng loạt</h2>
          <p className="muted-2" style={{ marginTop: 4 }}>Mỗi dòng một từ theo dạng: từ khóa, mức độ, lý do. Mức độ là nhẹ, vừa hoặc nặng; bỏ trống thì tính là vừa. Từ đã có sẽ được bỏ qua.</p>
        </div>
        <textarea className="textarea" rows={5} required value={bulk} onChange={(e) => setBulk(e.target.value)} placeholder={'hàng xách tay, vừa, Khó chứng minh nguồn gốc\nthuốc trị, nặng, Công dụng y tế'} aria-label="Danh sách từ khóa" />
        {bulkRes && <Alert kind={bulkRes.errors.length ? 'warn' : 'ok'}>Đã thêm {bulkRes.added} từ, bỏ qua {bulkRes.skipped} từ trùng.{bulkRes.errors.length > 0 && <> Lỗi: {bulkRes.errors.join('; ')}.</>}</Alert>}
        <div><button className="btn">Nhập danh sách</button></div>
      </form>
    </>
  )
}

/* ---------- Người dùng ---------- */
function Users() {
  const { me } = useAuth()
  const toast = useToast()
  const [users, setUsers] = useState([])
  const [q, setQ] = useState('')
  const [error, setError] = useState('')
  const load = useCallback(() => api('/admin/users').then(setUsers).catch((e) => setError(e.message)), [])
  useEffect(() => { load() }, [load])

  async function patch(u, body, question, msg) {
    if (!window.confirm(question)) return
    setError('')
    try { await api(`/admin/users/${u.id}`, { method: 'PUT', body }); toast(msg); load() } catch (e) { setError(e.message) }
  }
  const shown = users.filter((u) => (u.email + ' ' + (u.shop || '')).toLowerCase().includes(q.trim().toLowerCase()))

  return (
    <>
      {error && <div style={{ marginBottom: 14 }}><Alert kind="bad">{error}</Alert></div>}
      <section className="panel">
        <div className="panel-head">
          <h2>{q ? `${shown.length} / ${users.length}` : users.length} tài khoản</h2>
          <div className="input-suffix" style={{ width: 260 }}>
            <input className="input" placeholder="Tìm email hoặc tên shop" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Tìm người dùng" />
            <span><Search size={15} /></span>
          </div>
        </div>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Email</th><th>Vai trò</th><th>Trạng thái</th><th>Shop</th><th className="r">Mục đã lưu</th><th>Ngày tạo</th><th className="act flow" /></tr></thead>
            <tbody>
              {shown.map((u) => {
                const self = u.id === me.id
                return (
                  <tr key={u.id}>
                    <td><b>{u.email}</b>{self && <small className="muted"> (bạn)</small>}</td>
                    <td><span className={`badge ${u.role === 'admin' ? 'ok' : 'neutral'}`}>{u.role === 'admin' ? 'Quản trị' : 'Người bán'}</span></td>
                    <td><span className={`badge ${u.is_active ? 'ok' : 'bad'}`}>{u.is_active ? 'Hoạt động' : 'Đã khóa'}</span></td>
                    <td className="wrap">{u.shop ? <>{u.shop}<br /><small className="muted">{u.category}</small></> : <span className="muted">Chưa thiết lập</span>}</td>
                    <td className="r">{u.saved}</td><td>{fmtDate(u.created_at)}</td>
                    <td className="act flow">
                      {!self && <>
                        <button className="btn ghost sm" onClick={() => patch(u, { role: u.role === 'admin' ? 'seller' : 'admin' },
                          u.role === 'admin' ? `Gỡ quyền quản trị của ${u.email}?` : `Cấp quyền quản trị cho ${u.email}? Người này sẽ sửa được bảng phí và quản lý tài khoản.`,
                          'Đã đổi vai trò')}>{u.role === 'admin' ? 'Gỡ quyền quản trị' : 'Cấp quyền quản trị'}</button>
                        <button className={`btn sm ${u.is_active ? 'danger' : 'ghost'}`} onClick={() => patch(u, { is_active: !u.is_active },
                          u.is_active ? `Khóa tài khoản ${u.email}? Người này sẽ bị đăng xuất và không đăng nhập lại được.` : `Mở khóa tài khoản ${u.email}?`,
                          u.is_active ? 'Đã khóa tài khoản' : 'Đã mở khóa tài khoản')}>{u.is_active ? 'Khóa' : 'Mở khóa'}</button>
                      </>}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </section>
    </>
  )
}

/* ---------- Nhật ký ---------- */
const ACTIONS = {
  'fee.add': 'Thêm dòng phí', 'fee.delete': 'Xóa dòng phí', 'fbs.add': 'Thêm biểu phí FBS', 'fbs.delete': 'Xóa biểu phí FBS',
  'keyword.add': 'Thêm từ khóa', 'keyword.update': 'Sửa từ khóa', 'keyword.delete': 'Xóa từ khóa', 'keyword.bulk': 'Nhập từ khóa hàng loạt',
  'user.role': 'Đổi vai trò', 'user.lock': 'Khóa tài khoản', 'user.unlock': 'Mở khóa tài khoản', 'user.password': 'Đổi mật khẩu quản trị',
}

function Audit() {
  const [rows, setRows] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => { api('/admin/audit?limit=200').then(setRows).catch((e) => setError(e.message)) }, [])
  if (error) return <Alert kind="bad">{error}</Alert>
  if (!rows) return null
  return (
    <section className="panel">
      <div className="panel-head"><h2>{rows.length} thao tác gần nhất</h2><small className="muted">Mọi thay đổi về phí, từ khóa và tài khoản đều được ghi lại, không sửa hay xóa được.</small></div>
      {rows.length === 0 ? <Empty title="Chưa có thao tác nào">Nhật ký bắt đầu ghi từ thay đổi đầu tiên của quản trị viên.</Empty> : (
        <div className="table-wrap">
          <table>
            <thead><tr><th>Thời gian</th><th>Người thực hiện</th><th>Thao tác</th><th>Chi tiết</th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id}><td>{fmtDateTime(r.created_at)}</td><td>{r.actor}</td><td><b>{ACTIONS[r.action] || r.action}</b></td><td className="wrap">{r.detail}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

const TABS = [['overview', 'Tổng quan', Overview], ['fees', 'Bảng phí sàn', Fees], ['fbs', 'Phí FBS', AdminFbs], ['kws', 'Từ khóa vi phạm', Keywords], ['users', 'Người dùng', Users], ['audit', 'Nhật ký', Audit]]

export default function Admin() {
  const [tab, setTab] = useState('overview')
  const Current = TABS.find((t) => t[0] === tab)[2]
  return (
    <>
      <PageHead title="Quản trị">Theo dõi hệ thống, cấu hình phí và từ khóa, quản lý tài khoản. Mọi tính toán của người bán dựa trên số liệu cấu hình ở đây.</PageHead>
      <div className="tabs" role="tablist">
        {TABS.map(([k, label]) => <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? 'on' : ''} onClick={() => setTab(k)}>{label}</button>)}
      </div>
      <Current />
    </>
  )
}
