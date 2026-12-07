import { Link, Navigate, NavLink, Outlet, Route, Routes } from 'react-router-dom'
import { Calculator, FileText, Layers, LayoutDashboard, LogOut, Package, Settings2, UserRound, Warehouse } from 'lucide-react'
import { useAuth } from './auth'
import Auth from './pages/Auth'
import Onboarding from './pages/Onboarding'
import Dashboard from './pages/Dashboard'
import Pricing from './pages/Pricing'
import Listing from './pages/Listing'
import Bundling from './pages/Bundling'
import Admin from './pages/Admin'
import Products from './pages/Products'
import Fbs from './pages/Fbs'
import Account from './pages/Account'

function Shell() {
  const { me, logout } = useAuth()
  const link = (to, Icon, label, end) => (
    <NavLink to={to} end={end}><Icon size={18} />{label}</NavLink>
  )
  return (
    <div className="app">
      <aside className="side">
        <Link className="brand" to="/"><span className="brand-mark">L</span>Launchpad</Link>
        <nav className="nav" aria-label="Điều hướng chính">
          {link('/', LayoutDashboard, 'Tổng quan', true)}
          <div className="nav-group">Chuẩn bị bán hàng</div>
          {link('/listing', FileText, 'Niêm yết sản phẩm')}
          {link('/pricing', Calculator, 'Định giá an toàn')}
          {link('/bundling', Layers, 'Combo từ đơn hàng')}
          <div className="nav-group">Hàng hóa và kho</div>
          {link('/products', Package, 'Sản phẩm')}
          {link('/fbs', Warehouse, 'Gửi kho FBS')}
          {me.role === 'admin' && <><div className="nav-group">Hệ thống</div>{link('/admin', Settings2, 'Quản trị')}</>}
        </nav>
        <div className="side-foot">
          <div className="who">{me.shop?.name || me.email}</div>
          <Link className="link-btn" to="/account"><UserRound size={15} />Tài khoản</Link>
          <button className="link-btn" onClick={logout}><LogOut size={15} />Đăng xuất</button>
        </div>
      </aside>
      <main className="main"><Outlet /></main>
    </div>
  )
}

function Protected() {
  const { me, loading } = useAuth()
  if (loading) return null
  if (!me) return <Navigate to="/login" replace />
  if (!me.onboarded) return <Navigate to="/onboarding" replace />
  return <Shell />
}

function AdminOnly({ children }) {
  const { me } = useAuth()
  return me.role === 'admin' ? children : <Navigate to="/" replace />
}

export default function App() {
  const { me, loading } = useAuth()
  if (loading) return null
  return (
    <Routes>
      <Route path="/login" element={me ? <Navigate to="/" replace /> : <Auth />} />
      <Route path="/onboarding" element={!me ? <Navigate to="/login" replace /> : <Onboarding />} />
      <Route element={<Protected />}>
        <Route index element={<Dashboard />} />
        <Route path="listing" element={<Listing />} />
        <Route path="pricing" element={<Pricing />} />
        <Route path="bundling" element={<Bundling />} />
        <Route path="products" element={<Products />} />
        <Route path="fbs" element={<Fbs />} />
        <Route path="account" element={<Account />} />
        <Route path="admin" element={<AdminOnly><Admin /></AdminOnly>} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
