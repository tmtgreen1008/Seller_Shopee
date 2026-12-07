import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Calculator, Check, FileText, Layers, Store, Warehouse } from 'lucide-react'
import { api, vnd } from '../api'
import { useAuth } from '../auth'
import { Empty, PageHead, STATUS } from '../ui'

export default function Dashboard() {
  const { me } = useAuth()
  const [listings, setListings] = useState(null)
  const [pricings, setPricings] = useState(null)

  useEffect(() => {
    api('/history?kind=listing&limit=5').then(setListings).catch(() => setListings([]))
    api('/history?kind=pricing&limit=5').then(setPricings).catch(() => setPricings([]))
  }, [])

  const nList = listings?.length ?? 0
  const nPrice = pricings?.length ?? 0
  const steps = [
    { done: !!me.shop, icon: Store, title: 'Thiết lập shop', text: me.shop ? `${me.shop.name} · ${me.shop.category}` : 'Chọn ngành hàng để hệ thống áp đúng mức phí.', to: '/onboarding', cta: me.shop ? 'Xem lại' : 'Thiết lập' },
    { done: nList > 0, icon: FileText, title: 'Viết niêm yết đầu tiên', text: 'Tên chuẩn SEO, mô tả có cấu trúc và kiểm tra từ khóa dễ bị sàn gỡ.', to: '/listing', cta: nList ? 'Viết thêm' : 'Bắt đầu' },
    { done: nPrice > 0, icon: Calculator, title: 'Định giá trước khi đăng', text: 'Biết giá hòa vốn và giá bán để có lời sau khi trừ phí sàn.', to: '/pricing', cta: nPrice ? 'Tính thêm' : 'Bắt đầu' },
    { done: false, icon: Layers, title: 'Tìm combo từ đơn hàng', text: 'Khi đã có đơn, tìm sản phẩm hay được mua cùng nhau để ghép combo.', to: '/bundling', cta: 'Mở' },
    ...(me.shop?.uses_fbs ? [{ done: false, icon: Warehouse, title: 'Lập kế hoạch gửi kho FBS', text: 'So sánh FBS với tự giao và tính lượng hàng nên gửi cho từng SKU.', to: '/fbs', cta: 'Mở' }] : []),
  ]

  return (
    <>
      <PageHead title={`Chào ${me.shop?.name || 'bạn'}`}>
        Những việc nên làm theo thứ tự trước và sau khi shop có đơn đầu tiên.
      </PageHead>

      <div className="grid-2" style={{ gridTemplateColumns: 'minmax(0, 6fr) minmax(0, 5fr)' }}>
        <section className="panel">
          <div className="panel-head"><h2>Hành trình của shop</h2></div>
          <div className="journey">
            {steps.map(({ done, icon: Icon, title, text, to, cta }) => (
              <div key={title} className={`step ${done ? 'done' : ''}`}>
                <div className="step-ico">{done ? <Check size={18} /> : <Icon size={18} />}</div>
                <div><h3>{title}</h3><p>{text}</p></div>
                <Link className={`btn sm ${done ? 'ghost' : ''}`} to={to}>{cta}</Link>
              </div>
            ))}
          </div>
        </section>

        <div>
          <section className="panel">
            <div className="panel-head"><h2>Định giá gần đây</h2><Link to="/pricing">Tất cả</Link></div>
            {pricings === null ? null : pricings.length === 0 ? (
              <Empty title="Chưa có kịch bản giá">Tính giá cho sản phẩm đầu tiên rồi bấm “Lưu kịch bản”.</Empty>
            ) : pricings.map((p) => (
              <div className="hist" key={p.id}>
                <div><b>{p.title}</b><br /><small className="muted">Lãi {vnd(p.payload.summary.profit)} / đơn</small></div>
                <span className={`badge ${STATUS[p.payload.summary.status].cls}`}>{STATUS[p.payload.summary.status].label}</span>
              </div>
            ))}
          </section>
          <section className="panel">
            <div className="panel-head"><h2>Niêm yết gần đây</h2><Link to="/listing">Tất cả</Link></div>
            {listings === null ? null : listings.length === 0 ? (
              <Empty title="Chưa có niêm yết">Soạn tên và mô tả sản phẩm rồi lưu lại để dùng khi đăng.</Empty>
            ) : listings.map((l) => (
              <div className="hist" key={l.id}>
                <div><b>{l.title}</b><br /><small className="muted">{new Date(l.created_at + 'Z').toLocaleDateString('vi-VN')}</small></div>
                <span className={`badge ${l.payload.issues === 0 ? 'ok' : 'warn'}`}>{l.payload.issues === 0 ? 'Không vi phạm' : `${l.payload.issues} cảnh báo`}</span>
              </div>
            ))}
          </section>
        </div>
      </div>
    </>
  )
}
