import { ref, computed } from 'vue'

export const categories = [
  { id: 'all', label: '全部批發品項' },
  { id: 'beverage', label: '咖啡與飲品原料' },
  { id: 'dairy-cold', label: '乳品與冷鏈生鮮' },
  { id: 'packaging', label: '外帶包材與餐具' },
  { id: 'dry-goods', label: '主食乾貨與調味' },
  { id: 'cleaning', label: '商用清潔耗材' }
]

export const catalogProducts = [
  {
    id: 'NW-BEV-01',
    sku: 'SKU-88412',
    category: 'beverage',
    categoryLabel: '咖啡與飲品原料',
    name: '高地莊園特級阿拉比卡咖啡豆（營業用整箱）',
    spec: '1kg × 6 包 / 箱（單箱 6kg）· 現貨充足',
    stock: 85,
    unitPrice: 3480,
    minQty: 1,
    tempZone: 'ambient',
    tempLabel: '常溫',
    badge: '量販熱銷'
  },
  {
    id: 'NW-BEV-08',
    sku: 'SKU-88905',
    category: 'beverage',
    categoryLabel: '咖啡與飲品原料',
    name: '錫蘭莊園業務用紅茶葉（手搖萃取整箱）',
    spec: '3kg × 4 袋 / 箱（單箱 12kg）· 庫存 42 箱',
    stock: 42,
    unitPrice: 2180,
    minQty: 1,
    tempZone: 'ambient',
    tempLabel: '常溫',
    badge: '企業常購'
  },
  {
    id: 'NW-DRY-02',
    sku: 'SKU-64219',
    category: 'dairy-cold',
    categoryLabel: '乳品與冷鏈生鮮',
    name: '北海道十勝業務專用鮮奶油乳脂（1L 整箱）',
    spec: '1L × 12 瓶 / 箱（單箱 13kg）· 庫存 32 箱',
    stock: 32,
    unitPrice: 2640,
    minQty: 1,
    tempZone: 'chilled',
    tempLabel: '冷藏 0–7°C',
    badge: '低溫冷鏈'
  },
  {
    id: 'NW-FRZ-05',
    sku: 'SKU-71044',
    category: 'dairy-cold',
    categoryLabel: '乳品與冷鏈生鮮',
    name: '急凍去骨雞腿排（餐飲中央廚房整箱）',
    spec: '2kg × 6 包 / 箱（單箱 12kg）· 庫存 27 箱',
    stock: 27,
    unitPrice: 2890,
    minQty: 1,
    tempZone: 'frozen',
    tempLabel: '冷凍 -18°C',
    badge: '低溫冷鏈'
  },
  {
    id: 'NW-PKG-04',
    sku: 'SKU-51903',
    category: 'packaging',
    categoryLabel: '外帶包材與餐具',
    name: '食品級牛皮紙外帶餐盒＋防漏扣蓋組',
    spec: '500 組 / 箱（含扣蓋）· 庫存 48 箱',
    stock: 48,
    unitPrice: 1290,
    minQty: 1,
    tempZone: 'ambient',
    tempLabel: '常溫',
    badge: '量販優惠'
  },
  {
    id: 'NW-PKG-11',
    sku: 'SKU-52318',
    category: 'packaging',
    categoryLabel: '外帶包材與餐具',
    name: '雙層隔熱外帶咖啡紙杯（12oz 整箱）',
    spec: '1,000 只 / 箱（不含杯蓋）· 庫存 64 箱',
    stock: 64,
    unitPrice: 1450,
    minQty: 1,
    tempZone: 'ambient',
    tempLabel: '常溫',
    badge: '企業常購'
  },
  {
    id: 'NW-DRY-12',
    sku: 'SKU-77410',
    category: 'dry-goods',
    categoryLabel: '主食乾貨與調味',
    name: '義大利杜蘭小麥筆管麵（餐飲業務用袋）',
    spec: '5kg × 4 包 / 箱（單箱 20kg）· 庫存 63 箱',
    stock: 63,
    unitPrice: 1620,
    minQty: 1,
    tempZone: 'ambient',
    tempLabel: '常溫',
    badge: '量販熱銷'
  },
  {
    id: 'NW-CLN-09',
    sku: 'SKU-30277',
    category: 'cleaning',
    categoryLabel: '商用清潔耗材',
    name: '商用廚房去油汙濃縮清潔劑（補充桶裝）',
    spec: '4L × 4 桶 / 箱（單箱 16L）· 庫存 19 箱',
    stock: 19,
    unitPrice: 1850,
    minQty: 1,
    tempZone: 'ambient',
    tempLabel: '常溫',
    badge: '企業常購'
  }
]

export const cartItems = ref([
  {
    id: 'NW-BEV-01',
    sku: 'SKU-88412',
    name: '高地莊園特級阿拉比卡咖啡豆（營業用整箱）',
    spec: '1kg × 6 包 / 箱（單箱 6kg）· 現貨充足',
    unitPrice: 3480,
    qty: 2,
    minQty: 1,
    tempZone: 'ambient',
    tempLabel: '常溫',
    badge: '量販熱銷',
    selected: true
  },
  {
    id: 'NW-DRY-02',
    sku: 'SKU-64219',
    name: '北海道十勝業務專用鮮奶油乳脂（1L 整箱）',
    spec: '1L × 12 瓶 / 箱（單箱 13kg）· 庫存 32 箱',
    unitPrice: 2640,
    qty: 2,
    minQty: 1,
    tempZone: 'chilled',
    tempLabel: '冷藏 0–7°C',
    badge: '低溫冷鏈',
    selected: true
  }
])

export const orderHistory = ref([
  {
    orderNo: 'NW-20261208',
    status: 'SHIPPED', // 'PENDING_PAYMENT' | 'PAID_READY_TO_SHIP' | 'SHIPPED'
    submittedAt: '2026/12/08 10:15',
    companyName: '北風連鎖餐飲股份有限公司',
    taxId: '24581930',
    poNumber: 'PO-202612-0038',
    shippingTitle: '常溫企業貨運（新竹物流）',
    paymentTitle: 'B2B 企業先買後付（第三方金流即時核額・30 天付款）',
    totalBoxes: 10,
    grandTotal: 25620,
    items: [
      {
        id: 'NW-BEV-01',
        sku: 'SKU-88412',
        name: '高地莊園特級阿拉比卡咖啡豆（營業用整箱）',
        spec: '1kg × 6 包 / 箱（單箱 6kg）· 現貨充足',
        unitPrice: 3480,
        qty: 5,
        minQty: 1,
        tempZone: 'ambient',
        tempLabel: '常溫',
        badge: '量販熱銷'
      },
      {
        id: 'NW-PKG-04',
        sku: 'SKU-51903',
        name: '食品級牛皮紙外帶餐盒＋防漏扣蓋組',
        spec: '500 組 / 箱（含扣蓋）· 庫存 48 箱',
        unitPrice: 1290,
        qty: 5,
        minQty: 1,
        tempZone: 'ambient',
        tempLabel: '常溫',
        badge: '量販優惠'
      }
    ]
  },
  {
    orderNo: 'NW-20261211',
    status: 'PAID_READY_TO_SHIP',
    submittedAt: '2026/12/11 15:42',
    companyName: '北風連鎖餐飲股份有限公司',
    taxId: '24581930',
    poNumber: 'PO-202612-0041',
    shippingTitle: '低溫冷鏈貨運（冷藏 0–7°C / 冷凍 -18°C）',
    paymentTitle: '企業網銀 / ATM 專屬虛擬帳號匯款',
    totalBoxes: 4,
    grandTotal: 12527,
    items: [
      {
        id: 'NW-DRY-02',
        sku: 'SKU-64219',
        name: '北海道十勝業務專用鮮奶油乳脂（1L 整箱）',
        spec: '1L × 12 瓶 / 箱（單箱 13kg）· 庫存 32 箱',
        unitPrice: 2640,
        qty: 2,
        minQty: 1,
        tempZone: 'chilled',
        tempLabel: '冷藏 0–7°C',
        badge: '低溫冷鏈'
      },
      {
        id: 'NW-FRZ-05',
        sku: 'SKU-71044',
        name: '急凍去骨雞腿排（餐飲中央廚房整箱）',
        spec: '2kg × 6 包 / 箱（單箱 12kg）· 庫存 27 箱',
        unitPrice: 2890,
        qty: 2,
        minQty: 1,
        tempZone: 'frozen',
        tempLabel: '冷凍 -18°C',
        badge: '低溫冷鏈'
      }
    ]
  }
])

export const ambientFreeThreshold = 15000

export function addProductToCart(product, boxesToAdd = 1) {
  const safeBoxes = Math.max(1, Number(boxesToAdd) || 1)
  const existing = cartItems.value.find((item) => item.id === product.id)

  if (existing) {
    existing.qty += safeBoxes
    existing.selected = true
  } else {
    cartItems.value.push({
      id: product.id,
      sku: product.sku,
      name: product.name,
      spec: product.spec,
      unitPrice: product.unitPrice,
      qty: safeBoxes,
      minQty: product.minQty || 1,
      tempZone: product.tempZone,
      tempLabel: product.tempLabel,
      badge: product.badge,
      selected: true
    })
  }
}

export function reorderFromOrder(order) {
  if (!order || !Array.isArray(order.items)) return
  for (const line of order.items) {
    addProductToCart(line, line.qty)
  }
}

export function formatTWD(amount) {
  return `NT$ ${Number(amount || 0).toLocaleString('zh-TW')}`
}

export const cartTotalBoxes = computed(() =>
  cartItems.value.reduce((sum, item) => sum + item.qty, 0)
)