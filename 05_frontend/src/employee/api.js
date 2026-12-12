import { clearSession, session } from './session'

// 開發時由 Vite proxy 轉到 http://127.0.0.1:8000；部署時由 Nginx 轉發
const BASE = import.meta.env.VITE_EMPLOYEE_API_BASE || '/api/employee'

export class ApiError extends Error {
  constructor(status, message) {
    super(message)
    this.status = status
  }
}

async function request(method, path, { body, query } = {}) {
  const headers = { 'Content-Type': 'application/json' }
  if (session.token) headers.Authorization = `Bearer ${session.token}`

  let url = BASE + path
  if (query) {
    const params = new URLSearchParams()
    Object.entries(query).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') params.set(k, v)
    })
    const qs = params.toString()
    if (qs) url += `?${qs}`
  }

  let res
  try {
    res = await fetch(url, { method, headers, body: body ? JSON.stringify(body) : undefined })
  } catch {
    throw new ApiError(0, '無法連線到伺服器，請確認後端是否已啟動')
  }

  const data = await res.json().catch(() => null)
  if (!res.ok) {
    let message = `請求失敗（${res.status}）`
    if (typeof data?.detail === 'string') message = data.detail
    else if (Array.isArray(data?.detail)) message = '輸入格式不正確'

    if (res.status === 401 && path !== '/auth/login' && session.token) {
      clearSession()
      window.dispatchEvent(new CustomEvent('employee:unauthorized'))
    }
    throw new ApiError(res.status, message)
  }
  return data
}

export const api = {
  login: (employeeId, password) =>
    request('POST', '/auth/login', { body: { employee_id: Number(employeeId), password } }),
  changePassword: (oldPassword, newPassword) =>
    request('PUT', '/auth/password', { body: { old_password: oldPassword, new_password: newPassword } }),
  territories: () => request('GET', '/me/territories'),
  orders: (query) => request('GET', '/me/orders', { query }),
  order: (orderId) => request('GET', `/orders/${orderId}`),
  sendRestock: (orderId, quantities) =>
    request('POST', `/orders/${orderId}/restock-notifications`, {
      body: { product_ids: Object.keys(quantities).map(Number), quantities },
    }),
  restockNotifications: (orderId) => request('GET', '/restock-notifications', { query: { order_id: orderId } }),
  stock: () => request('GET', '/stock'),
  setRestockQty: (productId, qty) => request('PUT', `/stock/${productId}`, { body: { restock_qty: qty } }),
  requestSupply: (productId) => request('POST', `/stock/${productId}/supply-requests`),
  receiveSupply: (requestId) => request('POST', `/supply-requests/${requestId}/receive`),
  health: () => request('GET', '/health'),
}
