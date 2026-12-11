const moneyFormatter = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })

export const money = (v) => moneyFormatter.format(Number(v || 0))

export const date = (v) => (v ? v.slice(0, 10) : '—')

export const dateTime = (v) => (v ? new Date(v).toLocaleString('zh-TW', { hour12: false }) : '—')

export const percent = (v) => (Number(v) ? `${Math.round(Number(v) * 100)}%` : '—')

export const statusLabel = { pending: '未出貨', shipped: '已出貨' }
