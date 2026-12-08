<script setup>
import { ref, computed } from 'vue'

const buyerInfo = ref({
  companyName: '北風連鎖餐飲股份有限公司',
  taxId: '24581930',
  contactName: '林採購',
  phone: '02-2700-8899',
  address: '台北市大安區信義路四段 188 號 7 樓',
  deliverySlot: 'rocket-fresh',
  paymentMethod: 'monthly-30',
  invoiceType: 'triplicate',
  poNumber: 'PO-202612-0042',
  note: '請由貨梯進場，收貨前先致電採購窗口'
})

const requiredFields = [
  { key: 'companyName', label: '公司名稱（買受人）' },
  { key: 'taxId', label: '統一編號' },
  { key: 'contactName', label: '採購聯絡人' },
  { key: 'phone', label: '聯絡電話' },
  { key: 'address', label: '企業收貨地址' },
  { key: 'invoiceType', label: '發票開立方式' }
]

const fieldErrors = ref({})
const validationSummary = ref('')

const cartItems = ref([
  {
    id: 'NW-BEV-01',
    sku: 'SKU-88412',
    name: '高地莊園特級阿拉比卡咖啡豆（營業用整箱）',
    spec: '1kg × 6 包 / 箱 · 現貨充足',
    unitPrice: 3480,
    qty: 2,
    minQty: 1,
    badge: '火箭速配',
    selected: true
  },
  {
    id: 'NW-PKG-04',
    sku: 'SKU-51903',
    name: '食品級牛皮紙外帶餐盒＋防漏扣蓋組',
    spec: '500 組 / 箱 · 庫存 48 箱',
    unitPrice: 1290,
    qty: 5,
    minQty: 1,
    badge: '量販優惠',
    selected: true
  },
  {
    id: 'NW-CLN-09',
    sku: 'SKU-30277',
    name: '商用廚房去油汙濃縮清潔劑（補充桶裝）',
    spec: '4L × 4 桶 / 箱 · 庫存 19 箱',
    unitPrice: 1850,
    qty: 1,
    minQty: 1,
    badge: '企業常購',
    selected: true
  },
  {
    id: 'NW-DRY-12',
    sku: 'SKU-77410',
    name: '義大利杜蘭小麥筆管麵（餐飲業務用袋）',
    spec: '5kg × 4 包 / 箱 · 庫存 63 箱',
    unitPrice: 1620,
    qty: 2,
    minQty: 1,
    badge: '火箭速配',
    selected: false
  }
])

const submittedOrder = ref(null)
const freeShippingThreshold = 15000

const selectedItems = computed(() => cartItems.value.filter((item) => item.selected))

const allSelected = computed({
  get: () => cartItems.value.length > 0 && cartItems.value.every((item) => item.selected),
  set: (val) => {
    cartItems.value.forEach((item) => {
      item.selected = Boolean(val)
    })
  }
})

const totalBoxes = computed(() =>
  selectedItems.value.reduce((sum, item) => sum + item.qty, 0)
)

const subtotalBeforeTax = computed(() =>
  selectedItems.value.reduce((sum, item) => sum + item.unitPrice * item.qty, 0)
)

const bulkDiscount = computed(() => (totalBoxes.value >= 10 ? 800 : 0))

const shippingFee = computed(() => {
  if (selectedItems.value.length === 0) return 0
  return subtotalBeforeTax.value >= freeShippingThreshold ? 0 : 600
})

const taxAmount = computed(() =>
  Math.round(Math.max(0, subtotalBeforeTax.value - bulkDiscount.value) * 0.05)
)

const grandTotal = computed(
  () =>
    Math.max(0, subtotalBeforeTax.value - bulkDiscount.value) +
    shippingFee.value +
    taxAmount.value
)

const freeShippingProgress = computed(() =>
  Math.min(100, Math.round((subtotalBeforeTax.value / freeShippingThreshold) * 100))
)

const remainingForFreeShipping = computed(() =>
  Math.max(0, freeShippingThreshold - subtotalBeforeTax.value)
)

function clearFieldError(key) {
  if (fieldErrors.value[key]) {
    const next = { ...fieldErrors.value }
    delete next[key]
    fieldErrors.value = next
  }
  if (Object.keys(fieldErrors.value).length === 0) {
    validationSummary.value = ''
  }
}

function validateBuyerInfo() {
  const nextErrors = {}
  const missingLabels = []

  for (const field of requiredFields) {
    const val = String(buyerInfo.value[field.key] ?? '').trim()
    if (!val) {
      nextErrors[field.key] = `請填寫${field.label}`
      missingLabels.push(field.label)
    }
  }

  const cleanTaxId = String(buyerInfo.value.taxId ?? '').trim()
  if (cleanTaxId && !/^\d{8}$/.test(cleanTaxId)) {
    nextErrors.taxId = '統一編號須為 8 碼數字'
    if (!missingLabels.includes('統一編號')) {
      missingLabels.push('統一編號（須為 8 碼數字）')
    }
  }

  fieldErrors.value = nextErrors

  if (missingLabels.length > 0) {
    validationSummary.value = `請先完成必填欄位：${missingLabels.join('、')}`
    return false
  }

  validationSummary.value = ''
  return true
}

function updateQty(item, delta) {
  const next = item.qty + delta
  if (next >= item.minQty) {
    item.qty = next
  }
}

function removeItem(id) {
  cartItems.value = cartItems.value.filter((item) => item.id !== id)
}

function formatTWD(amount) {
  return `NT$ ${amount.toLocaleString('zh-TW')}`
}

function submitB2BOrder() {
  if (selectedItems.value.length === 0) return
  if (!validateBuyerInfo()) return

  submittedOrder.value = {
    orderNo: `B2B-${Date.now().toString().slice(-8)}`,
    submittedAt: new Date().toLocaleString('zh-TW'),
    companyName: buyerInfo.value.companyName.trim(),
    taxId: buyerInfo.value.taxId.trim(),
    poNumber: buyerInfo.value.poNumber.trim(),
    itemCount: selectedItems.value.length,
    totalBoxes: totalBoxes.value,
    grandTotal: grandTotal.value,
    paymentMethod: buyerInfo.value.paymentMethod
  }
}
</script>

<template>
  <div class="b2b-page">
    <header class="top-bar">
      <div class="top-bar-inner">
        <div class="brand-group">
          <span class="brand-badge">ROCKET B2B</span>
          <h1 class="brand-title">企業快速採購結帳中心</h1>
          <span class="env-tag">Northwind 供應鏈專區</span>
        </div>
        <div class="step-indicator">
          <span class="step done">01 採購清單</span>
          <span class="step-divider">›</span>
          <span class="step active">02 企業結帳與發票</span>
          <span class="step-divider">›</span>
          <span class="step">03 訂單成立</span>
        </div>
      </div>
    </header>

    <section class="promo-banner">
      <div class="promo-inner">
        <div class="promo-text">
          <strong class="promo-highlight">火箭企業配送</strong>
          <span v-if="remainingForFreeShipping > 0">
            再採購 <strong>{{ formatTWD(remainingForFreeShipping) }}</strong> 享企業免運（滿 {{ formatTWD(freeShippingThreshold) }} 免運）
          </span>
          <span v-else class="success-text">
            ✓ 已達企業免運門檻（{{ formatTWD(freeShippingThreshold) }}）
          </span>
          <span class="sep">|</span>
          <span v-if="totalBoxes < 10">
            選購滿 <strong>10 箱</strong> 現折 <strong>NT$ 800</strong>（目前 {{ totalBoxes }} 箱）
          </span>
          <span v-else class="success-text">
            ✓ 已享滿 10 箱量販折抵 NT$ 800（目前 {{ totalBoxes }} 箱）
          </span>
        </div>
        <div class="progress-track">
          <div class="progress-fill" :style="{ width: `${freeShippingProgress}%` }"></div>
        </div>
      </div>
    </section>

    <div v-if="submittedOrder" class="order-modal-backdrop" @click.self="submittedOrder = null">
      <div class="order-modal">
        <div class="modal-header">
          <span class="modal-tag">採購單已建立</span>
          <button class="close-btn" @click="submittedOrder = null">✕</button>
        </div>
        <h2>企業訂單送出成功</h2>
        <p class="modal-sub">已將採購需求送交供應商審核與倉儲備貨。</p>
        <div class="receipt-box">
          <div class="receipt-row">
            <span>訂單編號</span>
            <strong>{{ submittedOrder.orderNo }}</strong>
          </div>
          <div class="receipt-row">
            <span>採購企業</span>
            <strong>{{ submittedOrder.companyName }}（{{ submittedOrder.taxId }}）</strong>
          </div>
          <div class="receipt-row">
            <span>內部採購單號</span>
            <strong>{{ submittedOrder.poNumber || '未填寫' }}</strong>
          </div>
          <div class="receipt-row">
            <span>品項 / 箱數</span>
            <strong>{{ submittedOrder.itemCount }} 項 / 共 {{ submittedOrder.totalBoxes }} 箱</strong>
          </div>
          <div class="receipt-row total">
            <span>含稅應付總額</span>
            <strong>{{ formatTWD(submittedOrder.grandTotal) }}</strong>
          </div>
        </div>
        <button class="primary-btn full" @click="submittedOrder = null">繼續檢視結帳頁</button>
      </div>
    </div>

    <main class="checkout-container">
      <div class="left-column">
        <section class="card">
          <div class="card-header">
            <label class="checkbox-label">
              <input type="checkbox" v-model="allSelected" class="item-check" />
              <span>全選採購商品（已選 {{ selectedItems.length }} / {{ cartItems.length }} 項）</span>
            </label>
            <span class="box-summary">合計 {{ totalBoxes }} 箱</span>
          </div>

          <div v-if="cartItems.length === 0" class="empty-cart">
            目前沒有採購商品，請重新加入商品。
          </div>

          <div v-else class="item-list">
            <div
              v-for="item in cartItems"
              :key="item.id"
              class="item-row"
              :class="{ unchecked: !item.selected }"
            >
              <input type="checkbox" v-model="item.selected" class="item-check" />

              <div class="item-thumb">
                <span>{{ item.sku }}</span>
              </div>

              <div class="item-info">
                <div class="item-badges">
                  <span class="badge-rocket">{{ item.badge }}</span>
                  <span class="sku-code">{{ item.sku }}</span>
                </div>
                <h3 class="item-name">{{ item.name }}</h3>
                <p class="item-spec">{{ item.spec }}</p>
              </div>

              <div class="item-actions">
                <div class="qty-control">
                  <button
                    type="button"
                    class="qty-btn"
                    :disabled="item.qty <= item.minQty"
                    @click="updateQty(item, -1)"
                  >
                    −
                  </button>
                  <span class="qty-value">{{ item.qty }} 箱</span>
                  <button type="button" class="qty-btn" @click="updateQty(item, 1)">＋</button>
                </div>

                <div class="price-col">
                  <div class="line-total">{{ formatTWD(item.unitPrice * item.qty) }}</div>
                  <div class="unit-price">{{ formatTWD(item.unitPrice) }} / 箱</div>
                  <button type="button" class="remove-link" @click="removeItem(item.id)">移除</button>
                </div>
              </div>
            </div>
          </div>
        </section>

        <section class="card">
          <div class="section-header-row">
            <h2 class="section-title">企業收貨與統一編號資訊</h2>
            <span class="req-legend"><span class="req-star">*</span> 為必填欄位</span>
          </div>

          <div v-if="validationSummary" class="validation-alert">
            {{ validationSummary }}
          </div>

          <div class="form-grid">
            <div class="form-field" :class="{ 'has-error': fieldErrors.companyName }">
              <label>公司名稱（買受人）<span class="req-star">*</span></label>
              <input
                v-model="buyerInfo.companyName"
                type="text"
                placeholder="請輸入公司全銜"
                @input="clearFieldError('companyName')"
              />
              <span v-if="fieldErrors.companyName" class="field-error">{{ fieldErrors.companyName }}</span>
            </div>

            <div class="form-field" :class="{ 'has-error': fieldErrors.taxId }">
              <label>統一編號<span class="req-star">*</span></label>
              <input
                v-model="buyerInfo.taxId"
                type="text"
                maxlength="8"
                placeholder="8 碼統編"
                @input="clearFieldError('taxId')"
              />
              <span v-if="fieldErrors.taxId" class="field-error">{{ fieldErrors.taxId }}</span>
            </div>

            <div class="form-field" :class="{ 'has-error': fieldErrors.contactName }">
              <label>採購聯絡人<span class="req-star">*</span></label>
              <input
                v-model="buyerInfo.contactName"
                type="text"
                @input="clearFieldError('contactName')"
              />
              <span v-if="fieldErrors.contactName" class="field-error">{{ fieldErrors.contactName }}</span>
            </div>

            <div class="form-field" :class="{ 'has-error': fieldErrors.phone }">
              <label>聯絡電話<span class="req-star">*</span></label>
              <input
                v-model="buyerInfo.phone"
                type="text"
                @input="clearFieldError('phone')"
              />
              <span v-if="fieldErrors.phone" class="field-error">{{ fieldErrors.phone }}</span>
            </div>

            <div class="form-field full-span" :class="{ 'has-error': fieldErrors.address }">
              <label>企業收貨地址<span class="req-star">*</span></label>
              <input
                v-model="buyerInfo.address"
                type="text"
                @input="clearFieldError('address')"
              />
              <span v-if="fieldErrors.address" class="field-error">{{ fieldErrors.address }}</span>
            </div>

            <div class="form-field">
              <label>內部採購單號（PO / 驗收編號）<span class="opt-tag">（選填）</span></label>
              <input
                v-model="buyerInfo.poNumber"
                type="text"
                placeholder="若公司有內部編號可填寫"
              />
            </div>

            <div class="form-field" :class="{ 'has-error': fieldErrors.invoiceType }">
              <label>發票開立方式<span class="req-star">*</span></label>
              <select
                v-model="buyerInfo.invoiceType"
                @change="clearFieldError('invoiceType')"
              >
                <option value="triplicate">三聯式電子發票（附統編）</option>
                <option value="b2b-carrier">企業電子發票載具</option>
              </select>
              <span v-if="fieldErrors.invoiceType" class="field-error">{{ fieldErrors.invoiceType }}</span>
            </div>

            <div class="form-field full-span">
              <label>倉儲 / 卸貨備註<span class="opt-tag">（選填）</span></label>
              <input
                v-model="buyerInfo.note"
                type="text"
                placeholder="例如：貨梯時段、聯絡窗口提醒（無特殊需求可留空）"
              />
            </div>
          </div>
        </section>

        <section class="card">
          <h2 class="section-title">配送時效與企業付款方式</h2>

          <div class="option-group">
            <label class="option-card" :class="{ active: buyerInfo.deliverySlot === 'rocket-fresh' }">
              <input type="radio" value="rocket-fresh" v-model="buyerInfo.deliverySlot" />
              <div>
                <div class="option-title">火箭速配・隔日企業送達</div>
                <div class="option-desc">下午 16:00 前下單，最快隔日送達指定門市或倉庫</div>
              </div>
            </label>

            <label class="option-card" :class="{ active: buyerInfo.deliverySlot === 'scheduled' }">
              <input type="radio" value="scheduled" v-model="buyerInfo.deliverySlot" />
              <div>
                <div class="option-title">指定企業倉儲時段進場</div>
                <div class="option-desc">適合大宗箱數，可配合貨梯與驗收窗口時段</div>
              </div>
            </label>
          </div>

          <div class="option-group mt-12">
            <label class="option-card" :class="{ active: buyerInfo.paymentMethod === 'monthly-30' }">
              <input type="radio" value="monthly-30" v-model="buyerInfo.paymentMethod" />
              <div>
                <div class="option-title">企業月結 30 天（已核准額度）</div>
                <div class="option-desc">依對帳單週期統一請款，免每次逐筆刷卡</div>
              </div>
            </label>

            <label class="option-card" :class="{ active: buyerInfo.paymentMethod === 'bank-transfer' }">
              <input type="radio" value="bank-transfer" v-model="buyerInfo.paymentMethod" />
              <div>
                <div class="option-title">企業網銀 / 臨櫃匯款</div>
                <div class="option-desc">核對統編與匯款帳號後安排出貨</div>
              </div>
            </label>

            <label class="option-card" :class="{ active: buyerInfo.paymentMethod === 'corporate-card' }">
              <input type="radio" value="corporate-card" v-model="buyerInfo.paymentMethod" />
              <div>
                <div class="option-title">企業商務信用卡</div>
                <div class="option-desc">支援 Visa / MasterCard 企業卡一次付清</div>
              </div>
            </label>
          </div>
        </section>
      </div>

      <aside class="right-column">
        <div class="summary-card">
          <h2 class="summary-title">結帳金額明細</h2>

          <div class="summary-row">
            <span>選取商品（{{ selectedItems.length }} 項 / {{ totalBoxes }} 箱）</span>
            <span>{{ formatTWD(subtotalBeforeTax) }}</span>
          </div>

          <div class="summary-row">
            <span>企業量販折抵</span>
            <span :class="{ discount: bulkDiscount > 0 }">
              {{ bulkDiscount > 0 ? `−${formatTWD(bulkDiscount)}` : 'NT$ 0' }}
            </span>
          </div>

          <div class="summary-row">
            <span>企業物流運費</span>
            <span :class="{ free: shippingFee === 0 && selectedItems.length > 0 }">
              {{ shippingFee === 0 && selectedItems.length > 0 ? '免運費' : formatTWD(shippingFee) }}
            </span>
          </div>

          <div class="summary-row">
            <span>營業稅（5%）</span>
            <span>{{ formatTWD(taxAmount) }}</span>
          </div>

          <hr class="divider" />

          <div class="total-row">
            <span>應付總金額（含稅）</span>
            <strong class="grand-total">{{ formatTWD(grandTotal) }}</strong>
          </div>

          <div class="invoice-preview">
            <div>買受人：{{ buyerInfo.companyName || '—' }}</div>
            <div>統編：{{ buyerInfo.taxId || '—' }}</div>
          </div>

          <button
            type="button"
            class="primary-btn full checkout-btn"
            :disabled="selectedItems.length === 0"
            @click="submitB2BOrder"
          >
            確認送出企業採購單（{{ formatTWD(grandTotal) }}）
          </button>

          <p class="disclaimer">
            送出即表示同意 B2B 企業採購條款與 Northwind 庫存驗收規範。
          </p>
        </div>
      </aside>
    </main>
  </div>
</template>

<style scoped>
:global(html),
:global(body),
:global(#app) {
  margin: 0;
  padding: 0;
  width: 100%;
  max-width: none;
  display: block;
}

.b2b-page,
.b2b-page * {
  box-sizing: border-box;
}

.b2b-page {
  min-height: 100vh;
  width: 100%;
  background-color: #f3f5f8;
  color: #1c222b;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Noto Sans TC', sans-serif;
  padding-bottom: 56px;
}

.top-bar {
  background: #ffffff;
  border-bottom: 2px solid #0073e9;
  position: sticky;
  top: 0;
  z-index: 20;
}

.top-bar-inner {
  max-width: 1280px;
  margin: 0 auto;
  padding: 14px 24px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.brand-group {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.brand-badge {
  background: #e31837;
  color: #fff;
  font-weight: 800;
  font-size: 12px;
  letter-spacing: 0.6px;
  padding: 4px 8px;
  border-radius: 4px;
  white-space: nowrap;
}

.brand-title {
  margin: 0;
  font-size: 20px;
  font-weight: 700;
  white-space: nowrap;
}

.env-tag {
  font-size: 12px;
  color: #0073e9;
  background: #eef6ff;
  border: 1px solid #cce3ff;
  padding: 2px 8px;
  border-radius: 999px;
  white-space: nowrap;
}

.step-indicator {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 13px;
  color: #6b7685;
  white-space: nowrap;
}

.step.active {
  color: #0073e9;
  font-weight: 700;
}

.step.done {
  color: #16a34a;
  font-weight: 600;
}

.promo-banner {
  background: #ffffff;
  border-bottom: 1px solid #e5e9f0;
}

.promo-inner {
  max-width: 1280px;
  margin: 0 auto;
  padding: 10px 24px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.promo-text {
  font-size: 13px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.promo-highlight {
  color: #e31837;
}

.success-text {
  color: #15803d;
  font-weight: 600;
}

.sep {
  color: #cbd5e1;
}

.progress-track {
  width: 220px;
  height: 8px;
  background: #e2e8f0;
  border-radius: 999px;
  overflow: hidden;
  flex-shrink: 0;
}

.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, #0073e9, #e31837);
  transition: width 0.25s ease;
}

.checkout-container {
  max-width: 1280px;
  margin: 20px auto 0;
  padding: 0 24px;
  display: grid;
  grid-template-columns: minmax(0, 1fr) 340px;
  gap: 20px;
  align-items: start;
}

.left-column {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.card {
  background: #ffffff;
  border-radius: 10px;
  padding: 20px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding-bottom: 14px;
  border-bottom: 1px solid #edf0f5;
}

.checkbox-label {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 600;
  font-size: 14px;
  cursor: pointer;
}

.box-summary {
  font-size: 13px;
  font-weight: 600;
  color: #0073e9;
  white-space: nowrap;
}

.item-list {
  display: flex;
  flex-direction: column;
}

.item-row {
  display: grid;
  grid-template-columns: 20px 80px minmax(0, 1fr) auto;
  gap: 14px;
  align-items: center;
  padding: 16px 0;
  border-bottom: 1px solid #f1f5f9;
}

.item-row:last-child {
  border-bottom: none;
}

.item-row.unchecked {
  opacity: 0.55;
}

.item-check {
  width: 16px;
  height: 16px;
  accent-color: #0073e9;
  cursor: pointer;
  flex-shrink: 0;
}

.item-thumb {
  width: 80px;
  height: 80px;
  border-radius: 8px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  font-weight: 700;
  color: #475569;
  text-align: center;
  padding: 4px;
}

.item-info {
  min-width: 0;
}

.item-badges {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 6px;
}

.badge-rocket {
  background: #0073e9;
  color: #fff;
  font-size: 11px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 4px;
  white-space: nowrap;
  display: inline-block;
}

.sku-code {
  font-size: 12px;
  color: #64748b;
  white-space: nowrap;
}

.item-name {
  margin: 0 0 4px;
  font-size: 15px;
  font-weight: 700;
  line-height: 1.4;
}

.item-spec {
  margin: 0;
  font-size: 13px;
  color: #64748b;
  line-height: 1.4;
}

.item-actions {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-shrink: 0;
}

.qty-control {
  display: flex;
  align-items: center;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  overflow: hidden;
  white-space: nowrap;
}

.qty-btn {
  width: 28px;
  height: 30px;
  border: none;
  background: #f8fafc;
  cursor: pointer;
  font-size: 15px;
  font-weight: 700;
  color: #1e293b;
}

.qty-btn:disabled {
  opacity: 0.35;
  cursor: not-allowed;
}

.qty-value {
  min-width: 48px;
  text-align: center;
  font-size: 13px;
  font-weight: 600;
}

.price-col {
  text-align: right;
  min-width: 96px;
  white-space: nowrap;
}

.line-total {
  font-size: 16px;
  font-weight: 800;
  color: #0f172a;
}

.unit-price {
  font-size: 12px;
  color: #64748b;
  margin-top: 2px;
}

.remove-link {
  margin-top: 4px;
  background: none;
  border: none;
  color: #94a3b8;
  font-size: 12px;
  cursor: pointer;
  text-decoration: underline;
  padding: 0;
}

.remove-link:hover {
  color: #e31837;
}

.section-header-row {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 14px;
}

.section-title {
  margin: 0;
  font-size: 16px;
  font-weight: 700;
}

.req-legend {
  font-size: 12px;
  color: #64748b;
}

.req-star {
  color: #e31837;
  font-weight: 700;
  margin-left: 2px;
}

.opt-tag {
  color: #64748b;
  font-weight: 500;
  font-size: 12px;
  margin-left: 4px;
}

.validation-alert {
  background: #fef2f2;
  border: 1px solid #fecaca;
  color: #b91c1c;
  border-radius: 8px;
  padding: 10px 14px;
  font-size: 13px;
  font-weight: 600;
  margin-bottom: 14px;
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.form-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.form-field.full-span {
  grid-column: 1 / -1;
}

.form-field label {
  font-size: 13px;
  font-weight: 600;
  color: #334155;
}

.form-field input,
.form-field select {
  height: 38px;
  width: 100%;
  padding: 0 12px;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  font-size: 14px;
  background: #fff;
  color: #0f172a;
}

.form-field input:focus,
.form-field select:focus {
  outline: none;
  border-color: #0073e9;
}

.form-field.has-error input,
.form-field.has-error select {
  border-color: #e31837;
  background: #fffafa;
}

.field-error {
  font-size: 12px;
  color: #e31837;
  font-weight: 500;
}

.option-group {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.mt-12 {
  margin-top: 12px;
}

.option-card {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 12px 14px;
  border: 1px solid #dbe2ea;
  border-radius: 8px;
  cursor: pointer;
  transition: border-color 0.15s, background-color 0.15s;
}

.option-card.active {
  border-color: #0073e9;
  background: #f4f9ff;
}

.option-title {
  font-size: 14px;
  font-weight: 700;
}

.option-desc {
  font-size: 12px;
  color: #64748b;
  margin-top: 2px;
}

.right-column {
  position: sticky;
  top: 76px;
  min-width: 0;
}

.summary-card {
  background: #ffffff;
  border-radius: 10px;
  padding: 20px;
  box-shadow: 0 2px 8px rgba(15, 23, 42, 0.08);
  border: 1px solid #e2e8f0;
}

.summary-title {
  margin: 0 0 16px;
  font-size: 17px;
  font-weight: 700;
}

.summary-row {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  font-size: 14px;
  color: #475569;
  margin-bottom: 10px;
}

.discount {
  color: #e31837;
  font-weight: 700;
}

.free {
  color: #15803d;
  font-weight: 700;
}

.divider {
  border: none;
  border-top: 1px solid #e2e8f0;
  margin: 14px 0;
}

.total-row {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 8px;
  margin-bottom: 14px;
}

.total-row span {
  font-size: 15px;
  font-weight: 700;
}

.grand-total {
  font-size: 22px;
  font-weight: 800;
  color: #e31837;
  white-space: nowrap;
}

.invoice-preview {
  background: #f8fafc;
  border-radius: 6px;
  padding: 10px 12px;
  font-size: 12px;
  color: #475569;
  margin-bottom: 14px;
  line-height: 1.6;
  word-break: break-all;
}

.primary-btn {
  background: #0073e9;
  color: #ffffff;
  border: none;
  border-radius: 8px;
  padding: 13px 16px;
  font-size: 14px;
  font-weight: 700;
  cursor: pointer;
}

.primary-btn:hover:not(:disabled) {
  background: #005bb8;
}

.primary-btn:disabled {
  background: #94a3b8;
  cursor: not-allowed;
}

.checkout-btn {
  background: #e31837;
}

.checkout-btn:hover:not(:disabled) {
  background: #c4122d;
}

.full {
  width: 100%;
}

.disclaimer {
  margin: 10px 0 0;
  font-size: 11px;
  color: #94a3b8;
  text-align: center;
  line-height: 1.5;
}

.empty-cart {
  padding: 32px;
  text-align: center;
  color: #64748b;
  font-size: 14px;
}

.order-modal-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 50;
  padding: 16px;
}

.order-modal {
  background: #ffffff;
  border-radius: 12px;
  max-width: 440px;
  width: 100%;
  padding: 24px;
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.2);
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.modal-tag {
  background: #dcfce7;
  color: #15803d;
  font-size: 12px;
  font-weight: 700;
  padding: 3px 8px;
  border-radius: 999px;
}

.close-btn {
  background: none;
  border: none;
  font-size: 18px;
  cursor: pointer;
  color: #64748b;
}

.order-modal h2 {
  margin: 10px 0 4px;
  font-size: 20px;
}

.modal-sub {
  margin: 0 0 16px;
  font-size: 13px;
  color: #64748b;
}

.receipt-box {
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 12px 14px;
  margin-bottom: 18px;
}

.receipt-row {
  display: flex;
  justify-content: space-between;
  font-size: 13px;
  padding: 5px 0;
}

.receipt-row.total {
  border-top: 1px dashed #cbd5e1;
  margin-top: 6px;
  padding-top: 8px;
  font-size: 15px;
  color: #e31837;
}

@media (max-width: 1024px) {
  .checkout-container {
    grid-template-columns: 1fr;
  }

  .right-column {
    position: static;
  }
}

@media (max-width: 720px) {
  .item-row {
    grid-template-columns: 20px 68px minmax(0, 1fr);
  }

  .item-actions {
    grid-column: 3;
    justify-content: space-between;
    flex-wrap: wrap;
    margin-top: 6px;
  }

  .price-col {
    text-align: left;
  }

  .form-grid {
    grid-template-columns: 1fr;
  }
}
</style>