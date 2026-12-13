<script setup>
import { createOrder, fetchOrders, fetchProducts } from './api/client'
import { ref, computed, watch } from 'vue'
import { counties } from './data/counties'
import CatalogView from './views/CatalogView.vue'
import LoginView from './views/LoginView.vue'
import OrdersView from './views/OrdersView.vue'
import RepContact from './components/RepContact.vue'
import {
  cartItems,
  cartTotalBoxes,
  orderHistory,
  ambientFreeThreshold,
  maxOverStock,
  formatTWD
} from './data/mockData'

// 'login' (Enterprise Sign-In & Tax ID Setup) | 'catalog' (Catalog) | 'orders' (Order History) | 'checkout-flow' (01 Cart → 02 Checkout → 03 Order & Payment)
const activeTab = ref('catalog')
const currentStep = ref('cart')
const postLoginTab = ref('catalog')

const isLoggedIn = ref(false)
const currentCompany = ref(null)

function formatLocalDate(date) {
  const y = date.getFullYear()
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

function defaultRequiredDate(method) {
  const days = method === 'dedicated-van' ? 1 : 3
  const d = new Date()
  d.setDate(d.getDate() + days)
  return formatLocalDate(d)
}

const todayDateStr = formatLocalDate(new Date())
const userEditedRequiredDate = ref(false)

const buyerInfo = ref({
  companyName: '',
  taxId: '',
  contactName: '',
  phone: '',
  territoryId: '',
  address: '',
  shippingMethod: 'hct-ambient',
  requiredDate: defaultRequiredDate('hct-ambient'),
  paymentMethod: 'gateway-card',
  invoiceType: 'triplicate',
  poNumber: '',
  note: ''
})

watch(
  () => buyerInfo.value.shippingMethod,
  (method) => {
    if (!userEditedRequiredDate.value) {
      buyerInfo.value.requiredDate = defaultRequiredDate(method)
    }
  }
)

const requiredFields = [
  { key: 'companyName', label: 'Company Name (Buyer)' },
  { key: 'taxId', label: 'Tax ID' },
  { key: 'contactName', label: 'Buyer Contact' },
  { key: 'phone', label: 'Phone Number' },
  { key: 'territoryId', label: 'Delivery County / City' },
  { key: 'address', label: 'Delivery Address' },
  { key: 'invoiceType', label: 'Invoice Type' }
]

const fieldErrors = ref({})
const validationSummary = ref('')
const createdOrder = ref(null)
const copiedAccount = ref(false)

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

const coldBoxes = computed(() =>
  selectedItems.value
    .filter((item) => item.tempZone !== 'ambient')
    .reduce((sum, item) => sum + item.qty, 0)
)

const coldSubtotal = computed(() =>
  selectedItems.value
    .filter((item) => item.tempZone !== 'ambient')
    .reduce((sum, item) => sum + item.unitPrice * item.qty, 0)
)

const subtotalBeforeTax = computed(() =>
  selectedItems.value.reduce((sum, item) => sum + item.unitPrice * item.qty, 0)
)

const bulkDiscount = computed(() => (totalBoxes.value >= 10 ? 800 : 0))

function getTempLabel(item) {
  if (item.tempLabel) return item.tempLabel
  if (item.tempZone === 'chilled') return 'Chilled (0–7°C)'
  if (item.tempZone === 'frozen') return 'Frozen (-18°C)'
  return 'Ambient'
}

const shippingOptions = computed(() => {
  const boxes = totalBoxes.value
  const sub = subtotalBeforeTax.value
  const cBoxes = coldBoxes.value
  const cSub = coldSubtotal.value

  const hctFee =
    boxes === 0 ? 0 : sub >= 15000 ? 0 : 130 + Math.max(0, boxes - 1) * 90

  const expressFee = boxes === 0 ? 0 : sub >= 20000 ? 0 : 600

  const billableColdBoxes = cBoxes > 0 ? cBoxes : boxes
  const billableColdSub = cBoxes > 0 ? cSub : sub
  const coldFee =
    boxes === 0 ? 0 : billableColdSub >= 25000 ? 0 : billableColdBoxes * 225

  return [
    {
      id: 'hct-ambient',
      title: 'Ambient Commercial Freight (HCT Logistics)',
      desc: 'For ambient dry goods & packaging; free over NT$ 15,000 pre-tax, otherwise NT$ 130 first case + NT$ 90 / additional case',
      fee: hctFee,
      formulaNote:
        boxes === 0
          ? 'No items selected'
          : hctFee === 0
            ? 'Free freight unlocked (NT$ 15,000+)'
            : `1st case $130 + ${Math.max(0, boxes - 1)} × $90`
    },
    {
      id: 'dedicated-van',
      title: 'Dedicated Express Van (Urgent Route)',
      desc: 'Next-day store/warehouse delivery for orders placed before 16:00; free over NT$ 20,000 pre-tax, otherwise NT$ 600 flat route fee',
      fee: expressFee,
      formulaNote:
        boxes === 0
          ? 'No items selected'
          : expressFee === 0
            ? 'Free express van unlocked (NT$ 20,000+)'
            : 'Flat route fee per trip (any case count)'
    },
    {
      id: 'cold-chain',
      title: 'Cold-Chain Freight (Chilled 0–7°C / Frozen -18°C)',
      desc: 'Temperature-controlled van packed separately from ambient items (max 120 cm / 20 kg per case); free over NT$ 25,000 pre-tax, otherwise NT$ 225 / case',
      fee: coldFee,
      formulaNote:
        boxes === 0
          ? 'No items selected'
          : coldFee === 0
            ? 'Free cold-chain unlocked (NT$ 25,000+)'
            : `${billableColdBoxes} ${billableColdBoxes === 1 ? 'case' : 'cases'} × NT$ 225`
    }
  ]
})

const paymentOptions = [
  {
    id: 'gateway-card',
    title: 'Third-Party Commercial Payment Gateway (Corporate Card / Online Transfer)',
    desc: 'Redirected to an encrypted merchant checkout page after order creation; no card numbers stored locally, and order status updates automatically upon payment.'
  },
  {
    id: 'virtual-account',
    title: 'Corporate Online Banking / ATM Dedicated Virtual Account',
    desc: 'Generates a dedicated virtual account upon order placement for finance transfer by Tax ID and PO number, with automatic reconciliation.'
  },
  {
    id: 'b2b-bnpl',
    title: 'B2B Buy Now, Pay Later (Instant Credit Check · Net 30)',
    desc: 'Instant Tax ID credit evaluation upon submission with no prior paper contract required; settle within 30 days of invoice date.'
  }
]

const activeShippingOption = computed(
  () =>
    shippingOptions.value.find((opt) => opt.id === buyerInfo.value.shippingMethod) ||
    shippingOptions.value[0]
)

const activePaymentOption = computed(
  () =>
    paymentOptions.find((opt) => opt.id === buyerInfo.value.paymentMethod) ||
    paymentOptions[0]
)

const shippingFee = computed(() => activeShippingOption.value.fee)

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
  Math.min(100, Math.round((subtotalBeforeTax.value / ambientFreeThreshold) * 100))
)

const remainingForFreeShipping = computed(() =>
  Math.max(0, ambientFreeThreshold - subtotalBeforeTax.value)
)

async function handleLoginSuccess(companyProfile) {
  isLoggedIn.value = true
  currentCompany.value = {
    email: companyProfile.email,
    companyName: companyProfile.companyName,
    taxId: companyProfile.taxId
  }
  buyerInfo.value.companyName = companyProfile.companyName
  buyerInfo.value.taxId = companyProfile.taxId
  buyerInfo.value.contactName = companyProfile.contactName
  buyerInfo.value.phone = companyProfile.phone
  buyerInfo.value.territoryId = companyProfile.territoryId
  buyerInfo.value.address = companyProfile.address

  const targetTab = postLoginTab.value
  postLoginTab.value = 'catalog'
  if (targetTab === 'orders') {
    openOrders()
    return
  }

  openCatalog()
  try {
    orderHistory.value = await fetchOrders()
  } catch {
    // OrdersView handles error messaging when opened
  }
}

function handleLogout() {
  isLoggedIn.value = false
  currentCompany.value = null
  orderHistory.value = []
  buyerInfo.value.companyName = ''
  buyerInfo.value.taxId = ''
  buyerInfo.value.contactName = ''
  buyerInfo.value.phone = ''
  buyerInfo.value.territoryId = ''
  buyerInfo.value.address = ''
}

function openLogin(returnTo = 'catalog') {
  postLoginTab.value = returnTo
  activeTab.value = 'login'
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

function openCatalog() {
  activeTab.value = 'catalog'
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

function openOrders() {
  activeTab.value = 'orders'
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

function openCart() {
  fieldErrors.value = {}
  validationSummary.value = ''
  copiedAccount.value = false
  activeTab.value = 'checkout-flow'
  currentStep.value = 'cart'
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

// Items whose ordered quantity exceeds the current online stock
const shortageItems = ref([])
const shortageDialog = ref(null)
const exceedsLimit = computed(() => shortageItems.value.some((i) => i.shortage > maxOverStock))
const checkingStock = ref(false)
const stockError = ref('')

async function proceedToCheckout() {
  if (selectedItems.value.length === 0 || checkingStock.value) return
  checkingStock.value = true
  stockError.value = ''
  try {
    const products = await fetchProducts()
    const stockById = new Map(products.map((p) => [p.id, Math.max(0, p.stock)]))
    shortageItems.value = selectedItems.value
      .filter((item) => stockById.has(item.id) && item.qty > stockById.get(item.id))
      .map((item) => ({
        id: item.id,
        name: item.name,
        qty: item.qty,
        stock: stockById.get(item.id),
        shortage: item.qty - stockById.get(item.id)
      }))
  } catch {
    stockError.value = 'Unable to check current stock. Please try again.'
    return
  } finally {
    checkingStock.value = false
  }

  if (shortageItems.value.length > 0) {
    shortageDialog.value.showModal()
  } else {
    goToCheckout()
  }
}

function confirmShortage() {
  shortageDialog.value.close()
  goToCheckout()
}

function goToCheckout() {
  if (selectedItems.value.length === 0) return
  if (coldBoxes.value > 0 && buyerInfo.value.shippingMethod === 'hct-ambient') {
    buyerInfo.value.shippingMethod = 'cold-chain'
  }
  activeTab.value = 'checkout-flow'
  currentStep.value = 'checkout'
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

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
      nextErrors[field.key] = `Please enter ${field.label}`
      missingLabels.push(field.label)
    }
  }

  const cleanTaxId = String(buyerInfo.value.taxId ?? '').trim()
  if (cleanTaxId && !/^\d{8}$/.test(cleanTaxId)) {
    nextErrors.taxId = 'Tax ID must be an 8-digit number'
    if (!missingLabels.includes('Tax ID')) {
      missingLabels.push('Tax ID (8 digits)')
    }
  }

  fieldErrors.value = nextErrors

  if (missingLabels.length > 0) {
    validationSummary.value = `Please complete required fields: ${missingLabels.join(', ')}`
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

async function submitB2BOrder() {
  if (selectedItems.value.length === 0) return
  if (!validateBuyerInfo()) return

  try {
    const orderRecord = await createOrder({
      companyName: buyerInfo.value.companyName.trim(),
      taxId: buyerInfo.value.taxId.trim(),
      contactName: buyerInfo.value.contactName.trim(),
      phone: buyerInfo.value.phone.trim(),
      territoryId: buyerInfo.value.territoryId,
      address: buyerInfo.value.address.trim(),
      poNumber: buyerInfo.value.poNumber.trim(),
      requiredDate: buyerInfo.value.requiredDate,
      shippingMethodId: buyerInfo.value.shippingMethod,
      shippingTitle: activeShippingOption.value.title,
      shippingFee: shippingFee.value,
      paymentMethodId: buyerInfo.value.paymentMethod,
      paymentTitle: activePaymentOption.value.title,
      invoiceType: buyerInfo.value.invoiceType,
      items: selectedItems.value.map((i) => ({ ...i })),
      totalBoxes: totalBoxes.value,
      grandTotal: grandTotal.value
    })

    createdOrder.value = orderRecord
    if (isLoggedIn.value) {
      orderHistory.value = [orderRecord, ...orderHistory.value]
    }
    copiedAccount.value = false
    currentStep.value = 'confirmed'
    window.scrollTo({ top: 0, behavior: 'smooth' })
  } catch (err) {
    validationSummary.value = err.message || 'Failed to submit order.'
  }
}
async function copyVirtualAccount(acc) {
  try {
    await navigator.clipboard.writeText(acc)
    copiedAccount.value = true
  } catch {
    copiedAccount.value = true
  }
}

function simulatePaymentSuccess() {
  if (!createdOrder.value) return
  const paidAt = new Date().toLocaleString('en-US')
  createdOrder.value.status = 'PAID_READY_TO_SHIP'
  createdOrder.value.paidAt = paidAt
  const target = orderHistory.value.find((o) => o.orderNo === createdOrder.value.orderNo)
  if (target) {
    target.status = 'PAID_READY_TO_SHIP'
    target.paidAt = paidAt
  }
}
</script>

<template>
  <div class="b2b-page">
    <header class="top-bar">
      <div class="top-bar-inner">
        <div class="brand-group">
          <span class="brand-badge">NORTHWIND B2B</span>

          <nav class="main-nav">
            <button
              type="button"
              class="nav-tab"
              :class="{ active: activeTab === 'catalog' }"
              @click="openCatalog"
            >
              Catalog
            </button>
            <button
              type="button"
              class="nav-tab"
              :class="{ active: activeTab === 'checkout-flow' }"
              @click="openCart"
            >
              Cart ({{ cartItems.length }})
            </button>
            <button
              type="button"
              class="nav-tab"
              :class="{ active: activeTab === 'orders' }"
              @click="openOrders"
            >
              {{ isLoggedIn ? `Orders (${orderHistory.length})` : 'Orders' }}
            </button>
          </nav>
        </div>

        <div class="right-header-meta">
          <div v-if="activeTab === 'checkout-flow'" class="step-indicator">
            <button
              type="button"
              class="step-btn"
              :class="{ active: currentStep === 'cart', done: currentStep !== 'cart' }"
              @click="openCart"
            >
              01 Cart
            </button>
            <span class="step-divider">›</span>
            <span
              class="step"
              :class="{ active: currentStep === 'checkout', done: currentStep === 'confirmed' }"
            >
              02 Checkout
            </span>
            <span class="step-divider">›</span>
            <span class="step" :class="{ active: currentStep === 'confirmed' }">
              03 Order & Payment
            </span>
          </div>
          <div v-else class="cart-pill-summary">
            {{ cartItems.length }} {{ cartItems.length === 1 ? 'item' : 'items' }} / {{ cartTotalBoxes }} {{ cartTotalBoxes === 1 ? 'case' : 'cases' }}
          </div>

          <span class="header-sep">|</span>

          <template v-if="isLoggedIn && currentCompany">
            <span class="logged-in-pill">
              Signed in · {{ currentCompany.companyName }} ({{ currentCompany.taxId }})
            </span>
            <button type="button" class="account-ghost-btn" @click="handleLogout">
              Sign Out
            </button>
          </template>

          <template v-else>
            <span class="guest-pill">Not Signed In</span>
            <button
              type="button"
              class="login-action-btn"
              :class="{ active: activeTab === 'login' }"
              @click="openLogin('catalog')"
            >
              Sign In / Tax ID Setup
            </button>
          </template>

          <span class="header-sep">|</span>

          <a href="/employee.html" class="employee-portal-link" title="Go to Northwind Employee Portal">
            Employee Portal
          </a>
        </div>
      </div>
    </header>

    <section
      v-if="activeTab !== 'login' && !(activeTab === 'checkout-flow' && currentStep === 'confirmed')"
      class="promo-banner"
    >
      <div class="promo-inner">
        <div class="promo-text">
          <strong class="promo-highlight">Northwind Commercial Freight</strong>
          <span v-if="remainingForFreeShipping > 0">
            Add <strong>{{ formatTWD(remainingForFreeShipping) }}</strong> in ambient items for free ambient freight (threshold: {{ formatTWD(ambientFreeThreshold) }})
          </span>
          <span v-else class="success-text">
            ✓ Free ambient freight unlocked ({{ formatTWD(ambientFreeThreshold) }}+)
          </span>
          <span class="sep">|</span>
          <span v-if="totalBoxes < 10">
            Order <strong>10+ cases</strong> for <strong>NT$ 800</strong> bulk discount (currently {{ totalBoxes }} {{ totalBoxes === 1 ? 'case' : 'cases' }})
          </span>
          <span v-else class="success-text">
            ✓ NT$ 800 bulk discount applied on 10+ cases (currently {{ totalBoxes }} cases)
          </span>
        </div>
        <div class="progress-track">
          <div class="progress-fill" :style="{ width: `${freeShippingProgress}%` }"></div>
        </div>
      </div>
    </section>

    <LoginView v-if="activeTab === 'login'" @login-success="handleLoginSuccess" />

    <CatalogView
      v-else-if="activeTab === 'catalog'"
      :territory-id="buyerInfo.territoryId"
      @go-cart="openCart"
    />

    <OrdersView
      v-else-if="activeTab === 'orders'"
      :is-logged-in="isLoggedIn"
      :current-company="currentCompany"
      @open-login="openLogin('orders')"
      @go-cart="openCart"
      @go-catalog="openCatalog"
    />

    <main v-else-if="currentStep === 'confirmed' && createdOrder" class="confirmed-container">
      <section class="card status-hero-card">
        <div class="status-top">
          <span
            class="order-status-pill"
            :class="createdOrder.status === 'PENDING_PAYMENT' ? 'pill-pending' : 'pill-paid'"
          >
            {{
              createdOrder.status === 'PENDING_PAYMENT'
                ? 'Pending Payment (Awaiting Gateway Callback)'
                : 'Paid / Ready to Ship'
            }}
          </span>
          <span class="order-time">Created: {{ createdOrder.submittedAt }}</span>
        </div>

        <h2 class="confirmed-heading">
          {{
            createdOrder.status === 'PENDING_PAYMENT'
              ? `Purchase Order ${createdOrder.orderNo} created — complete your payment step`
              : `Payment confirmed — Purchase Order ${createdOrder.orderNo} is now Paid / Ready to Ship`
          }}
        </h2>
        <p class="confirmed-sub">
          {{
            createdOrder.status === 'PENDING_PAYMENT'
              ? 'Your purchase order is recorded and inventory is reserved. Complete payment or credit approval below to transition to Paid / Ready to Ship.'
              : `Settled at ${createdOrder.paidAt} (Gateway Ref: ${createdOrder.gatewayTradeNo}). E-invoice will be issued upon shipment.`
          }}
        </p>

        <div v-if="createdOrder.paymentMethodId === 'gateway-card'" class="gateway-box">
          <div class="gateway-header">
            <div>
              <div class="gateway-label">Third-Party Commercial Gateway (Corporate Card / Online Transfer)</div>
              <div class="gateway-title">External Encrypted Checkout Session</div>
            </div>
            <div class="gateway-amount">
              <span>Amount Due (incl. tax)</span>
              <strong>{{ formatTWD(createdOrder.grandTotal) }}</strong>
            </div>
          </div>
          <p class="mode-note">
            Passing Order No. <strong>{{ createdOrder.orderNo }}</strong> and Tax ID <strong>{{ createdOrder.taxId }}</strong> to the commercial payment gateway.
          </p>
          <div v-if="createdOrder.status === 'PENDING_PAYMENT'" class="gateway-actions">
            <button type="button" class="primary-btn checkout-btn" @click="simulatePaymentSuccess">
              Proceed to Gateway Payment ({{ formatTWD(createdOrder.grandTotal) }})
            </button>
            <button type="button" class="secondary-btn" @click="openOrders">
              View Order History
            </button>
          </div>
          <div v-else class="paid-banner">
            ✓ Payment callback received. Order status is now Paid / Ready to Ship.
          </div>
        </div>

        <div v-else-if="createdOrder.paymentMethodId === 'virtual-account'" class="gateway-box">
          <div class="gateway-header">
            <div>
              <div class="gateway-label">Dedicated Corporate Virtual Account</div>
              <div class="gateway-title">Transfer via Corporate Online Banking or ATM</div>
            </div>
            <div class="gateway-amount">
              <span>Transfer Amount (incl. tax)</span>
              <strong>{{ formatTWD(createdOrder.grandTotal) }}</strong>
            </div>
          </div>
          <div class="va-info">
            <div>Receiving Bank & Account Name: <strong>808 Cooperative Bank · Northwind B2B Collection</strong></div>
            <div>Dedicated Virtual Account: <strong class="mono-acc">{{ createdOrder.virtualAccount }}</strong></div>
            <div>Reconciliation Reference: Tax ID <strong>{{ createdOrder.taxId }}</strong> / PO <strong>{{ createdOrder.poNumber || 'N/A' }}</strong></div>
          </div>
          <div v-if="createdOrder.status === 'PENDING_PAYMENT'" class="gateway-actions">
            <button type="button" class="secondary-btn" @click="copyVirtualAccount(createdOrder.virtualAccount)">
              {{ copiedAccount ? '✓ Copied Virtual Account' : 'Copy Virtual Account' }}
            </button>
            <button type="button" class="primary-btn checkout-btn" @click="simulatePaymentSuccess">
              Simulate Bank Settlement (Mark as Paid)
            </button>
            <button type="button" class="secondary-btn" @click="openOrders">
              View Order History
            </button>
          </div>
          <div v-else class="paid-banner">
            ✓ Virtual account settlement confirmed. Order status is now Paid / Ready to Ship.
          </div>
        </div>

        <div v-else class="gateway-box">
          <div class="gateway-header">
            <div>
              <div class="gateway-label">B2B Buy Now, Pay Later (Net 30 · No Prior Paper Contract)</div>
              <div class="gateway-title">Instant Commercial Credit Check</div>
            </div>
            <div class="gateway-amount">
              <span>Net-30 Settlement Amount</span>
              <strong>{{ formatTWD(createdOrder.grandTotal) }}</strong>
            </div>
          </div>
          <div class="va-info">
            <div>Entity Evaluated: <strong>{{ createdOrder.taxId }}</strong> ({{ createdOrder.companyName }})</div>
            <div>Credit Status: <strong>{{ createdOrder.bnplCreditLimit }}</strong></div>
            <div>Payment Terms: Billed by partner gateway within <strong>30 days</strong> of invoice date</div>
          </div>
          <div v-if="createdOrder.status === 'PENDING_PAYMENT'" class="gateway-actions">
            <button type="button" class="primary-btn checkout-btn" @click="simulatePaymentSuccess">
              Submit Tax ID for Instant Credit Approval
            </button>
            <button type="button" class="secondary-btn" @click="openOrders">
              View Order History
            </button>
          </div>
          <div v-else class="paid-banner">
            ✓ Instant Net-30 credit approved. Order status is now Paid / Ready to Ship.
          </div>
        </div>

        <div class="confirmed-grid">
          <div class="info-block">
            <h3>Buyer & Invoice Details</h3>
            <p>Company: {{ createdOrder.companyName }}</p>
            <p>Tax ID: {{ createdOrder.taxId }}</p>
            <p>Internal PO No.: {{ createdOrder.poNumber || 'Not provided' }}</p>
          </div>
          <div class="info-block">
            <h3>Freight & Receiving Window</h3>
            <p>Shipping: {{ createdOrder.shippingTitle }}</p>
            <p>Contact: {{ createdOrder.contactName }} ({{ createdOrder.phone }})</p>
            <p>County / City: {{ createdOrder.county }}</p>
            <p>Address: {{ createdOrder.address }}</p>
          </div>
        </div>

        <div class="confirmed-items">
          <h3>Order Line Items ({{ createdOrder.items.length }} {{ createdOrder.items.length === 1 ? 'item' : 'items' }} / {{ createdOrder.totalBoxes }} {{ createdOrder.totalBoxes === 1 ? 'case' : 'cases' }})</h3>
          <div v-for="item in createdOrder.items" :key="item.id" class="confirmed-item-row">
            <span>[{{ getTempLabel(item) }}] {{ item.name }}</span>
            <span>{{ item.qty }} {{ item.qty === 1 ? 'case' : 'cases' }} × {{ formatTWD(item.unitPrice) }}</span>
            <strong>{{ formatTWD(item.unitPrice * item.qty) }}</strong>
          </div>
        </div>
      </section>
    </main>

    <main v-else class="checkout-container">
      <div v-if="currentStep === 'cart'" class="left-column">
        <section class="card">
          <div class="card-header">
            <label class="checkbox-label">
              <input type="checkbox" v-model="allSelected" class="item-check" />
              <span>Select All ({{ selectedItems.length }} / {{ cartItems.length }} {{ cartItems.length === 1 ? 'item' : 'items' }})</span>
            </label>
            <span class="box-summary">Selected: {{ totalBoxes }} {{ totalBoxes === 1 ? 'case' : 'cases' }} ({{ coldBoxes }} cold)</span>
          </div>

          <div v-if="cartItems.length === 0" class="empty-cart">
            Your cart is empty. Browse the Catalog to add wholesale cases.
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
                  <span
                    class="badge-temp"
                    :class="item.tempZone === 'ambient' ? 'temp-ambient' : 'temp-cold'"
                  >
                    {{ getTempLabel(item) }}
                  </span>
                  <span v-if="item.badge" class="badge-delivery">{{ item.badge }}</span>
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
                  <span class="qty-value">{{ item.qty }} {{ item.qty === 1 ? 'case' : 'cases' }}</span>
                  <button type="button" class="qty-btn" @click="updateQty(item, 1)">+</button>
                </div>

                <div class="price-col">
                  <div class="line-total">{{ formatTWD(item.unitPrice * item.qty) }}</div>
                  <div class="unit-price">{{ formatTWD(item.unitPrice) }} / case</div>
                  <button type="button" class="remove-link" @click="removeItem(item.id)">Remove</button>
                </div>
              </div>
            </div>
          </div>
        </section>
      </div>

      <div v-else class="left-column">
        <section class="card">
          <div class="card-header">
            <div>
              <h2 class="section-title">Review Order Items ({{ selectedItems.length }} {{ selectedItems.length === 1 ? 'item' : 'items' }} / {{ totalBoxes }} {{ totalBoxes === 1 ? 'case' : 'cases' }})</h2>
              <p class="sub-hint">Items and quantities are locked here; return to Cart to make changes</p>
            </div>
            <button type="button" class="back-link-btn" @click="openCart">
              ← Edit Cart
            </button>
          </div>

          <div class="readonly-list">
            <div v-for="item in selectedItems" :key="item.id" class="readonly-row">
              <div class="item-thumb small">
                <span>{{ item.sku }}</span>
              </div>
              <div class="item-info">
                <div class="item-badges">
                  <span
                    class="badge-temp"
                    :class="item.tempZone === 'ambient' ? 'temp-ambient' : 'temp-cold'"
                  >
                    {{ getTempLabel(item) }}
                  </span>
                  <span v-if="item.badge" class="badge-delivery">{{ item.badge }}</span>
                  <span class="sku-code">{{ item.sku }}</span>
                </div>
                <h3 class="item-name">{{ item.name }}</h3>
                <p class="item-spec">{{ item.spec }}</p>
              </div>
              <div class="readonly-qty">{{ item.qty }} {{ item.qty === 1 ? 'case' : 'cases' }}</div>
              <div class="price-col">
                <div class="line-total">{{ formatTWD(item.unitPrice * item.qty) }}</div>
                <div class="unit-price">{{ formatTWD(item.unitPrice) }} / case</div>
              </div>
            </div>
          </div>
        </section>

        <section class="card">
          <div class="section-header-row">
            <h2 class="section-title">Company Delivery & Tax ID Information</h2>
            <span class="req-legend"><span class="req-star">*</span> Required field</span>
          </div>

          <div v-if="validationSummary" class="validation-alert">
            {{ validationSummary }}
          </div>

          <div class="form-grid">
            <div class="form-field" :class="{ 'has-error': fieldErrors.companyName }">
              <label>Company Name (Buyer) <span class="req-star">*</span></label>
              <input
                v-model="buyerInfo.companyName"
                type="text"
                placeholder="Enter full legal company name"
                @input="clearFieldError('companyName')"
              />
              <span v-if="fieldErrors.companyName" class="field-error">{{ fieldErrors.companyName }}</span>
            </div>

            <div class="form-field" :class="{ 'has-error': fieldErrors.taxId }">
              <label>Tax ID <span class="req-star">*</span></label>
              <input
                v-model="buyerInfo.taxId"
                type="text"
                maxlength="8"
                placeholder="8-digit Tax ID"
                @input="clearFieldError('taxId')"
              />
              <span v-if="fieldErrors.taxId" class="field-error">{{ fieldErrors.taxId }}</span>
            </div>

            <div class="form-field" :class="{ 'has-error': fieldErrors.contactName }">
              <label>Buyer Contact <span class="req-star">*</span></label>
              <input
                v-model="buyerInfo.contactName"
                type="text"
                @input="clearFieldError('contactName')"
              />
              <span v-if="fieldErrors.contactName" class="field-error">{{ fieldErrors.contactName }}</span>
            </div>

            <div class="form-field" :class="{ 'has-error': fieldErrors.phone }">
              <label>Phone Number <span class="req-star">*</span></label>
              <input
                v-model="buyerInfo.phone"
                type="text"
                @input="clearFieldError('phone')"
              />
              <span v-if="fieldErrors.phone" class="field-error">{{ fieldErrors.phone }}</span>
            </div>

            <div class="form-field full-span" :class="{ 'has-error': fieldErrors.territoryId }">
              <label>Delivery County / City <span class="req-star">*</span></label>
              <select
                v-model="buyerInfo.territoryId"
                @change="clearFieldError('territoryId')"
              >
                <option value="" disabled>Select county / city</option>
                <option v-for="c in counties" :key="c.id" :value="c.id">{{ c.name }}</option>
              </select>
              <span v-if="fieldErrors.territoryId" class="field-error">{{ fieldErrors.territoryId }}</span>
            </div>

            <div class="form-field full-span" :class="{ 'has-error': fieldErrors.address }">
              <label>Delivery Address <span class="req-star">*</span></label>
              <input
                v-model="buyerInfo.address"
                type="text"
                @input="clearFieldError('address')"
              />
              <span v-if="fieldErrors.address" class="field-error">{{ fieldErrors.address }}</span>
            </div>

            <div class="form-field">
              <label>Internal PO Number <span class="opt-tag">(Optional)</span></label>
              <input
                v-model="buyerInfo.poNumber"
                type="text"
                placeholder="Optional internal PO or receiving reference"
              />
            </div>

            <div class="form-field" :class="{ 'has-error': fieldErrors.invoiceType }">
              <label>Invoice Type <span class="req-star">*</span></label>
              <select
                v-model="buyerInfo.invoiceType"
                @change="clearFieldError('invoiceType')"
              >
                <option value="triplicate">Triplicate E-Invoice (with Tax ID)</option>
                <option value="b2b-carrier">Corporate E-Invoice Carrier</option>
              </select>
              <span v-if="fieldErrors.invoiceType" class="field-error">{{ fieldErrors.invoiceType }}</span>
            </div>

            <div class="form-field">
              <label>Requested Delivery Date</label>
              <input
                v-model="buyerInfo.requiredDate"
                type="date"
                :min="todayDateStr"
                @input="userEditedRequiredDate = true"
              />
            </div>

            <div class="form-field">
              <label>Warehouse / Receiving Notes <span class="opt-tag">(Optional)</span></label>
              <input
                v-model="buyerInfo.note"
                type="text"
                placeholder="e.g., freight elevator hours, dock contact instructions"
              />
            </div>
          </div>
        </section>

        <section class="card">
          <div class="section-header-row">
            <h2 class="section-title">Shipping Method (Freight & Temperature Zone)</h2>
            <span class="shipping-summary-pill">
              {{ totalBoxes }} {{ totalBoxes === 1 ? 'case' : 'cases' }} selected ({{ coldBoxes }} cold)
            </span>
          </div>

          <div v-if="coldBoxes > 0 && buyerInfo.shippingMethod !== 'cold-chain'" class="cold-warning">
            Notice: Your selection includes <strong>{{ coldBoxes }} {{ coldBoxes === 1 ? 'case' : 'cases' }}</strong> of chilled/frozen items. Cold-Chain Freight is recommended to maintain temperature control.
          </div>

          <div class="option-group">
            <label
              v-for="opt in shippingOptions"
              :key="opt.id"
              class="option-card"
              :class="{ active: buyerInfo.shippingMethod === opt.id }"
            >
              <input type="radio" :value="opt.id" v-model="buyerInfo.shippingMethod" />
              <div class="option-main">
                <div class="option-title">{{ opt.title }}</div>
                <div class="option-desc">{{ opt.desc }}</div>
                <div class="formula-tag">{{ opt.formulaNote }}</div>
              </div>
              <div class="shipping-fee-col">
                <span class="fee-amount" :class="{ free: opt.fee === 0 }">
                  {{ opt.fee === 0 ? 'Free' : formatTWD(opt.fee) }}
                </span>
              </div>
            </label>
          </div>
        </section>

        <section class="card">
          <div class="section-header-row">
            <h2 class="section-title">Payment Method</h2>
            <span class="req-legend">Handled via partner commercial payment gateway</span>
          </div>

          <div class="option-group">
            <label
              v-for="pay in paymentOptions"
              :key="pay.id"
              class="option-card"
              :class="{ active: buyerInfo.paymentMethod === pay.id }"
            >
              <input type="radio" :value="pay.id" v-model="buyerInfo.paymentMethod" />
              <div class="option-main">
                <div class="option-title">{{ pay.title }}</div>
                <div class="option-desc">{{ pay.desc }}</div>
              </div>
            </label>
          </div>
        </section>
      </div>

      <aside class="right-column">
        <div class="summary-card">
          <h2 class="summary-title">
            {{ currentStep === 'cart' ? 'Order Estimate' : 'Order Summary' }}
          </h2>

          <div class="summary-row">
            <span>Selected ({{ selectedItems.length }} {{ selectedItems.length === 1 ? 'item' : 'items' }} / {{ totalBoxes }} {{ totalBoxes === 1 ? 'case' : 'cases' }})</span>
            <span>{{ formatTWD(subtotalBeforeTax) }}</span>
          </div>

          <div class="summary-row">
            <span>Bulk Case Discount</span>
            <span :class="{ discount: bulkDiscount > 0 }">
              {{ bulkDiscount > 0 ? `−${formatTWD(bulkDiscount)}` : 'NT$ 0' }}
            </span>
          </div>

          <div class="summary-row">
            <span>{{ activeShippingOption.title.split(' (')[0] }}</span>
            <span :class="{ free: shippingFee === 0 && selectedItems.length > 0 }">
              {{ shippingFee === 0 && selectedItems.length > 0 ? 'Free' : formatTWD(shippingFee) }}
            </span>
          </div>

          <div class="summary-row">
            <span>VAT (5%)</span>
            <span>{{ formatTWD(taxAmount) }}</span>
          </div>

          <hr class="divider" />

          <div class="total-row">
            <span>Total (incl. VAT)</span>
            <strong class="grand-total">{{ formatTWD(grandTotal) }}</strong>
          </div>

          <div v-if="currentStep === 'checkout'" class="invoice-preview">
            <div>Buyer: {{ buyerInfo.companyName || '—' }} ({{ buyerInfo.taxId || '—' }})</div>
            <div>Shipping: {{ activeShippingOption.title }}</div>
            <div>Payment: {{ activePaymentOption.title }}</div>
          </div>

          <button
            v-if="currentStep === 'cart'"
            type="button"
            class="primary-btn full"
            :disabled="selectedItems.length === 0 || checkingStock"
            @click="proceedToCheckout"
          >
            <template v-if="checkingStock">Checking stock...</template>
            <template v-else>
              Proceed to Checkout ({{ selectedItems.length }} {{ selectedItems.length === 1 ? 'item' : 'items' }})
            </template>
          </button>

          <template v-else>
            <button
              type="button"
              class="primary-btn full checkout-btn"
              :disabled="selectedItems.length === 0"
              @click="submitB2BOrder"
            >
              Place Order & Pay ({{ formatTWD(grandTotal) }})
            </button>
            <button type="button" class="secondary-btn full mt-8" @click="openCart">
              ← Edit Cart
            </button>
          </template>

          <p v-if="currentStep === 'cart' && stockError" class="stock-error" role="alert">{{ stockError }}</p>

          <p class="disclaimer">
            {{
              currentStep === 'cart'
                ? 'Next step: enter company delivery address, Tax ID, shipping method, and payment option.'
                : 'Submitting creates a Pending Payment order and opens the corresponding payment step.'
            }}
          </p>
        </div>
      </aside>
    </main>

    <dialog ref="shortageDialog" class="shortage-dialog" aria-labelledby="shortage-title">
      <h2 id="shortage-title">Insufficient Online Stock</h2>
      <p v-if="exceedsLimit">
        You can order up to {{ maxOverStock }} cases beyond our stock for each item. Please reduce the
        quantities marked below, or contact your sales representative for a larger order.
      </p>
      <p v-else>
        Our online stock cannot fully cover your order. We will order the missing quantity from our
        suppliers on your behalf, so these items may take longer to deliver.
      </p>
      <table>
        <thead>
          <tr>
            <th>Item</th>
            <th>Ordered</th>
            <th>In stock</th>
            <th>{{ exceedsLimit ? 'Beyond stock' : 'To be ordered for you' }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in shortageItems" :key="item.id">
            <td>{{ item.name }}</td>
            <td>{{ item.qty }}</td>
            <td>{{ item.stock }}</td>
            <td class="shortage-qty">
              {{ item.shortage }} {{ item.shortage === 1 ? 'case' : 'cases' }}
              <template v-if="item.shortage > maxOverStock">(max {{ maxOverStock }})</template>
            </td>
          </tr>
        </tbody>
      </table>
      <RepContact v-if="exceedsLimit" :territory-id="buyerInfo.territoryId" />
      <div class="shortage-actions">
        <button type="button" class="secondary-btn" @click="shortageDialog.close()">Back to Cart</button>
        <button v-if="!exceedsLimit" type="button" class="primary-btn" @click="confirmShortage">Agree & Continue</button>
      </div>
    </dialog>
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
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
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
  padding: 12px 24px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.brand-group,
.right-header-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.brand-badge {
  background: #0f3d7a;
  color: #fff;
  font-weight: 800;
  font-size: 12px;
  letter-spacing: 0.6px;
  padding: 5px 9px;
  border-radius: 4px;
  white-space: nowrap;
}

.main-nav {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-left: 8px;
}

.nav-tab {
  background: transparent;
  border: 1px solid transparent;
  color: #475569;
  font-size: 13px;
  font-weight: 600;
  padding: 6px 12px;
  border-radius: 6px;
  cursor: pointer;
}

.nav-tab:hover {
  background: #f1f5f9;
  color: #0f172a;
}

.nav-tab.active {
  background: #eef6ff;
  border-color: #bfdbfe;
  color: #0073e9;
  font-weight: 700;
}

.cart-pill-summary {
  font-size: 13px;
  font-weight: 700;
  color: #0f3d7a;
}

.header-sep {
  color: #cbd5e1;
}

.guest-pill {
  font-size: 12px;
  font-weight: 600;
  color: #64748b;
  background: #f1f5f9;
  padding: 4px 10px;
  border-radius: 999px;
}

.logged-in-pill {
  font-size: 12px;
  font-weight: 700;
  color: #15803d;
  background: #dcfce7;
  border: 1px solid #86efac;
  padding: 4px 10px;
  border-radius: 999px;
}

.login-action-btn {
  background: #0073e9;
  color: #ffffff;
  border: 1px solid #0073e9;
  font-size: 12px;
  font-weight: 700;
  padding: 6px 12px;
  border-radius: 6px;
  cursor: pointer;
}

.login-action-btn:hover {
  background: #005bb8;
}

.account-ghost-btn {
  background: #ffffff;
  color: #475569;
  border: 1px solid #cbd5e1;
  font-size: 12px;
  font-weight: 600;
  padding: 5px 10px;
  border-radius: 6px;
  cursor: pointer;
}

.account-ghost-btn:hover {
  border-color: #94a3b8;
  color: #0f172a;
}

.employee-portal-link {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  text-decoration: none;
  background: #f8fafc;
  color: #0f3d7a;
  border: 1px solid #cbd5e1;
  font-size: 12px;
  font-weight: 700;
  padding: 5px 10px;
  border-radius: 6px;
  white-space: nowrap;
  transition: background-color 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}

.employee-portal-link:hover {
  background: #0f3d7a;
  border-color: #0f3d7a;
  color: #ffffff;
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

.step-btn {
  background: none;
  border: none;
  padding: 0;
  font-size: 13px;
  color: #6b7685;
  cursor: pointer;
}

.step.active,
.step-btn.active {
  color: #0073e9;
  font-weight: 700;
}

.step.done,
.step-btn.done {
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
  color: #0f3d7a;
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
  background: linear-gradient(90deg, #0073e9, #0f3d7a);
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

.confirmed-container {
  max-width: 920px;
  margin: 24px auto 0;
  padding: 0 24px;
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

.status-hero-card {
  padding: 28px;
}

.status-top {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
}

.order-status-pill {
  font-size: 13px;
  font-weight: 700;
  padding: 4px 12px;
  border-radius: 999px;
}

.pill-pending {
  background: #fef3c7;
  color: #b45309;
  border: 1px solid #fcd34d;
}

.pill-paid {
  background: #dcfce7;
  color: #15803d;
  border: 1px solid #86efac;
}

.order-time {
  font-size: 12px;
  color: #64748b;
}

.confirmed-heading {
  margin: 0 0 8px;
  font-size: 20px;
  font-weight: 800;
}

.confirmed-sub {
  margin: 0 0 20px;
  font-size: 14px;
  color: #475569;
  line-height: 1.6;
}

.gateway-box {
  background: #f8fafc;
  border: 1px solid #cbd5e1;
  border-radius: 10px;
  padding: 18px;
  margin-bottom: 20px;
}

.gateway-header {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}

.gateway-label {
  font-size: 12px;
  color: #64748b;
}

.gateway-title {
  font-size: 15px;
  font-weight: 700;
  color: #0f172a;
  margin-top: 2px;
}

.mode-note {
  margin: 10px 0 0;
  font-size: 13px;
  color: #475569;
  line-height: 1.55;
}

.gateway-amount {
  text-align: right;
}

.gateway-amount span {
  display: block;
  font-size: 12px;
  color: #64748b;
}

.gateway-amount strong {
  font-size: 20px;
  color: #e31837;
}

.va-info {
  margin-top: 12px;
  padding: 12px;
  background: #ffffff;
  border: 1px dashed #94a3b8;
  border-radius: 8px;
  font-size: 13px;
  line-height: 1.75;
  color: #334155;
}

.mono-acc {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 14px;
  color: #0f3d7a;
}

.gateway-actions {
  margin-top: 16px;
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.paid-banner {
  margin-top: 14px;
  padding: 12px 14px;
  background: #ecfdf5;
  border: 1px solid #a7f3d0;
  color: #065f46;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 600;
}

.confirmed-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  margin-bottom: 20px;
}

.info-block {
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 14px;
}

.info-block h3,
.confirmed-items h3 {
  margin: 0 0 8px;
  font-size: 14px;
  font-weight: 700;
  color: #0f3d7a;
}

.info-block p {
  margin: 4px 0;
  font-size: 13px;
  color: #334155;
}

.confirmed-item-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto auto;
  gap: 12px;
  padding: 10px 0;
  border-bottom: 1px solid #f1f5f9;
  font-size: 13px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding-bottom: 14px;
  border-bottom: 1px solid #edf0f5;
}

.sub-hint {
  margin: 4px 0 0;
  font-size: 12px;
  color: #64748b;
}

.back-link-btn {
  background: #f8fafc;
  border: 1px solid #cbd5e1;
  color: #334155;
  font-size: 13px;
  font-weight: 600;
  padding: 6px 12px;
  border-radius: 6px;
  cursor: pointer;
  white-space: nowrap;
}

.back-link-btn:hover {
  border-color: #0073e9;
  color: #0073e9;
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

.item-list,
.readonly-list {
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

.readonly-row {
  display: grid;
  grid-template-columns: 64px minmax(0, 1fr) auto auto;
  gap: 14px;
  align-items: center;
  padding: 14px 0;
  border-bottom: 1px solid #f1f5f9;
}

.item-row:last-child,
.readonly-row:last-child {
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

.item-thumb.small {
  width: 64px;
  height: 64px;
}

.item-info {
  min-width: 0;
}

.item-badges {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 6px;
}

.badge-temp {
  font-size: 11px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 4px;
  white-space: nowrap;
}

.temp-ambient {
  background: #f1f5f9;
  color: #334155;
}

.temp-cold {
  background: #e0f2fe;
  color: #0369a1;
}

.badge-delivery {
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

.readonly-qty {
  font-size: 14px;
  font-weight: 700;
  color: #334155;
  background: #f1f5f9;
  padding: 4px 10px;
  border-radius: 6px;
  white-space: nowrap;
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
  min-width: 58px;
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

.shipping-summary-pill {
  font-size: 12px;
  font-weight: 600;
  color: #0f3d7a;
  background: #eef6ff;
  padding: 3px 10px;
  border-radius: 999px;
}

.cold-warning {
  background: #fffbeb;
  border: 1px solid #fde68a;
  color: #92400e;
  border-radius: 8px;
  padding: 10px 14px;
  font-size: 13px;
  margin-bottom: 12px;
  line-height: 1.5;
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

.mt-8 {
  margin-top: 8px;
}

.option-card {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 13px 14px;
  border: 1px solid #dbe2ea;
  border-radius: 8px;
  cursor: pointer;
  transition: border-color 0.15s, background-color 0.15s;
}

.option-card.active {
  border-color: #0073e9;
  background: #f4f9ff;
}

.option-main {
  flex: 1;
  min-width: 0;
}

.option-title {
  font-size: 14px;
  font-weight: 700;
}

.option-desc {
  font-size: 12px;
  color: #64748b;
  margin-top: 3px;
  line-height: 1.45;
}

.formula-tag {
  display: inline-block;
  margin-top: 6px;
  font-size: 11px;
  font-weight: 600;
  color: #0f3d7a;
  background: #e2e8f0;
  padding: 2px 8px;
  border-radius: 4px;
}

.option-card.active .formula-tag {
  background: #dbeafe;
}

.shipping-fee-col {
  text-align: right;
  white-space: nowrap;
  padding-left: 8px;
}

.fee-amount {
  font-size: 15px;
  font-weight: 800;
  color: #0f172a;
}

.fee-amount.free {
  color: #15803d;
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
  line-height: 1.65;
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

.shortage-dialog {
  margin: auto;
  width: min(560px, calc(100vw - 32px));
  padding: 24px;
  border: none;
  border-radius: 12px;
  color: #0f172a;
  background: #ffffff;
  box-shadow: 0 20px 50px rgba(15, 23, 42, 0.3);
}

.shortage-dialog::backdrop {
  background: rgba(15, 23, 42, 0.5);
}

.shortage-dialog h2 {
  margin: 0 0 8px;
  font-size: 18px;
  font-weight: 700;
}

.shortage-dialog p {
  margin: 0 0 16px;
  font-size: 14px;
  line-height: 1.6;
  color: #334155;
}

.shortage-dialog table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

.shortage-dialog th,
.shortage-dialog td {
  padding: 8px;
  border-bottom: 1px solid #e2e8f0;
  text-align: right;
}

.shortage-dialog th:first-child,
.shortage-dialog td:first-child {
  text-align: left;
}

.shortage-qty {
  font-weight: 700;
  color: #b91c1c;
}

.shortage-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 20px;
}

.stock-error {
  margin: 10px 0 0;
  font-size: 13px;
  color: #b91c1c;
}

.secondary-btn {
  background: #ffffff;
  color: #334155;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 10px 14px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}

.secondary-btn:hover {
  border-color: #0073e9;
  color: #0073e9;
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

  .readonly-row {
    grid-template-columns: 56px minmax(0, 1fr);
  }

  .readonly-qty,
  .readonly-row .price-col {
    grid-column: 2;
    justify-self: start;
    text-align: left;
  }

  .price-col {
    text-align: left;
  }

  .form-grid,
  .confirmed-grid {
    grid-template-columns: 1fr;
  }
}
</style>