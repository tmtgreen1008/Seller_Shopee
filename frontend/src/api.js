const BASE = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api'

export class ApiError extends Error {
  constructor(message, status) { super(message); this.status = status }
}

let onUnauthorized = () => {}
export const setUnauthorizedHandler = (fn) => { onUnauthorized = fn }

export const getToken = () => localStorage.getItem('token') || ''

function detail(d) {
  if (typeof d?.detail === 'string') return d.detail
  if (Array.isArray(d?.detail)) return 'Dữ liệu chưa hợp lệ, vui lòng kiểm tra lại các ô đã nhập.'
  return 'Có lỗi xảy ra, vui lòng thử lại.'
}

export async function api(path, { method = 'GET', body, form, raw } = {}) {
  const headers = {}
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  let payload
  if (form) payload = form
  else if (body !== undefined) { headers['Content-Type'] = 'application/json'; payload = JSON.stringify(body) }

  let res
  try {
    res = await fetch(BASE + path, { method, headers, body: payload })
  } catch {
    throw new ApiError('Không kết nối được máy chủ. Hãy kiểm tra backend đã chạy chưa.', 0)
  }
  if (res.status === 401 && token) onUnauthorized()
  if (!res.ok) throw new ApiError(detail(await res.json().catch(() => ({}))), res.status)
  if (raw) return res
  return res.json()
}

export async function login(email, password) {
  let res
  try {
    res = await fetch(BASE + '/auth/login', { method: 'POST', body: new URLSearchParams({ username: email, password }) })
  } catch {
    throw new ApiError('Không kết nối được máy chủ. Hãy kiểm tra backend đã chạy chưa.', 0)
  }
  const d = await res.json().catch(() => ({}))
  if (!res.ok) throw new ApiError(detail(d), res.status)
  return d
}

export function download(blob, filename) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}

export const vnd = (n) => `${Math.round(n).toLocaleString('vi-VN')}đ`
export const pct = (x, d = 1) => `${(x * 100).toFixed(d)}%`
