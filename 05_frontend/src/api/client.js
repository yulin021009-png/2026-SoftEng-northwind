const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:3001'

export async function fetchProducts() {
  const res = await fetch(`${API_BASE}/api/products`)
  const json = await res.json()
  if (!res.ok || !json.ok) {
    throw new Error(json.error || '讀取商品列表失敗')
  }
  return json.data
}

export async function fetchRepresentative(territoryId) {
  const res = await fetch(`${API_BASE}/api/representatives/${encodeURIComponent(territoryId)}`)
  const json = await res.json()
  if (!res.ok || !json.ok) {
    throw new Error(json.error || 'Failed to load representative.')
  }
  return json.data
}

export async function createOrder(payload) {
  const res = await fetch(`${API_BASE}/api/orders`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
  const json = await res.json()
  if (!res.ok || !json.ok) {
    throw new Error(json.error || 'Failed to create order.')
  }
  return json.data
}

export async function fetchOrders() {
  const res = await fetch(`${API_BASE}/api/orders`)
  const json = await res.json()
  if (!res.ok || !json.ok) {
    throw new Error(json.error || 'Failed to load orders.')
  }
  return json.data
}