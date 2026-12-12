import { ref, computed } from 'vue'

export const ambientFreeThreshold = 15000

// Cases a buyer may order beyond current stock; must match MAX_OVER_STOCK in 04_backend/index.js
export const maxOverStock = 10

export const cartItems = ref([])

export const orderHistory = ref([])

export const cartTotalBoxes = computed(() =>
  cartItems.value.reduce((sum, item) => sum + (Number(item.qty) || 0), 0)
)

const tempLabelMap = {
  ambient: 'Ambient',
  chilled: 'Chilled (0–7°C)',
  frozen: 'Frozen (-18°C)'
}

export function addProductToCart(product, qty = 1) {
  const addQty = Math.max(1, Number(qty) || 1)
  const existing = cartItems.value.find((item) => item.id === product.id)

  if (existing) {
    existing.qty += addQty
    existing.selected = true
    return
  }

  cartItems.value.push({
    id: product.id,
    productId: product.productId,
    sku: product.sku,
    name: product.name,
    spec: product.spec || 'Standard Case',
    tempZone: product.tempZone || 'ambient',
    tempLabel: product.tempLabel || tempLabelMap[product.tempZone] || 'Ambient',
    badge: product.badge || 'Wholesale Case',
    unitPrice: Number(product.unitPrice) || 0,
    minQty: 1,
    qty: addQty,
    selected: true
  })
}

export function reorderFromOrder(order) {
  if (!order || !Array.isArray(order.items)) return
  for (const item of order.items) {
    addProductToCart(item, item.qty)
  }
}

export function formatTWD(amount) {
  const num = Number(amount) || 0
  return `NT$ ${num.toLocaleString('en-US')}`
}