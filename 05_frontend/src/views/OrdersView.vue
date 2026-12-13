<script setup>
import { ref, computed, watch } from 'vue'
import { fetchOrders } from '../api/client'
import { orderHistory, reorderFromOrder, formatTWD } from '../data/mockData'

const props = defineProps({
  isLoggedIn: {
    type: Boolean,
    default: false
  },
  currentCompany: {
    type: Object,
    default: null
  }
})

const emit = defineEmits(['open-login', 'go-cart', 'go-catalog'])

const statusFilter = ref('all')
const loading = ref(false)
const errorMsg = ref('')
const expandedOrderNo = ref('')
const reorderedOrderNo = ref('')

const statusTabs = [
  { id: 'all', label: 'All Orders' },
  { id: 'PENDING_PAYMENT', label: 'Pending Payment' },
  { id: 'PAID_READY_TO_SHIP', label: 'Paid / Ready to Ship' },
  { id: 'SHIPPED', label: 'Shipped' }
]

async function loadOrders() {
  if (!props.isLoggedIn) {
    orderHistory.value = []
    expandedOrderNo.value = ''
    errorMsg.value = ''
    return
  }
  loading.value = true
  errorMsg.value = ''
  try {
    const dbOrders = await fetchOrders()
    orderHistory.value = dbOrders
    if (dbOrders.length > 0 && !expandedOrderNo.value) {
      expandedOrderNo.value = dbOrders[0].orderNo
    }
  } catch (err) {
    errorMsg.value = err.message || 'Failed to load orders.'
  } finally {
    loading.value = false
  }
}

watch(
  () => props.isLoggedIn,
  (loggedIn) => {
    if (loggedIn) {
      loadOrders()
    } else {
      orderHistory.value = []
      expandedOrderNo.value = ''
      errorMsg.value = ''
      loading.value = false
    }
  },
  { immediate: true }
)

const filteredOrders = computed(() => {
  if (statusFilter.value === 'all') return orderHistory.value
  return orderHistory.value.filter((o) => o.status === statusFilter.value)
})

function statusMeta(status) {
  if (status === 'PENDING_PAYMENT') {
    return { text: 'Pending Payment', cls: 'st-pending' }
  }
  if (status === 'PAID_READY_TO_SHIP') {
    return { text: 'Paid / Ready to Ship', cls: 'st-paid' }
  }
  return { text: 'Shipped', cls: 'st-shipped' }
}

function getTempLabel(item) {
  if (item.tempLabel) return item.tempLabel
  if (item.tempZone === 'chilled') return 'Chilled (0–7°C)'
  if (item.tempZone === 'frozen') return 'Frozen (-18°C)'
  return 'Ambient'
}

function toggleDetail(orderNo) {
  expandedOrderNo.value = expandedOrderNo.value === orderNo ? '' : orderNo
}

function handleReorder(order) {
  reorderFromOrder(order)
  reorderedOrderNo.value = order.orderNo
  emit('go-cart')
}
</script>

<template>
  <main class="orders-container">
    <section v-if="!isLoggedIn" class="login-gate-card">
      <span class="gate-tag">ENTERPRISE ACCOUNT REQUIRED</span>
      <h2 class="gate-heading">Sign in to view your order history</h2>
      <p class="gate-desc">
        For buyer privacy, past purchase orders, PO numbers, and one-click reorder history are hidden until you sign in with your corporate email and Tax ID.
      </p>
      <div class="gate-actions">
        <button type="button" class="gate-primary-btn" @click="emit('open-login')">
          Sign In / Tax ID Setup
        </button>
        <button type="button" class="secondary-btn" @click="emit('go-catalog')">
          Back to Catalog
        </button>
      </div>
    </section>

    <template v-else>
      <section class="orders-header-card">
        <div class="orders-header-top">
          <div>
            <h2 class="orders-heading">Order History & Quick Reorder</h2>
            <p class="orders-sub">
              <template v-if="currentCompany">
                Signed in as <strong>{{ currentCompany.companyName }}</strong> ({{ currentCompany.taxId }}) ·
              </template>
              Review past purchase orders, PO numbers, shipping and payment statuses, or reorder an entire order into your cart in one click.
            </p>
          </div>
          <div class="header-actions">
            <button type="button" class="secondary-btn" @click="loadOrders" :disabled="loading">
              {{ loading ? 'Refreshing...' : 'Refresh' }}
            </button>
            <button type="button" class="secondary-btn" @click="emit('go-catalog')">
              Back to Catalog
            </button>
            <button type="button" class="primary-btn" @click="emit('go-cart')">
              Go to Cart
            </button>
          </div>
        </div>

        <div class="filter-bar">
          <button
            v-for="tab in statusTabs"
            :key="tab.id"
            type="button"
            class="filter-pill"
            :class="{ active: statusFilter === tab.id }"
            @click="statusFilter = tab.id"
          >
            {{ tab.label }}
          </button>
        </div>
      </section>

      <div v-if="errorMsg" class="empty-orders">
        {{ errorMsg }}
      </div>

      <div v-else-if="loading" class="empty-orders">
        Loading orders from database...
      </div>

      <div v-else-if="filteredOrders.length === 0" class="empty-orders">
        No orders found for this status filter.
      </div>

      <div v-else class="order-list">
        <article v-for="order in filteredOrders" :key="order.orderNo" class="order-card">
          <div class="order-card-top">
            <div class="order-id-group">
              <span class="order-no">{{ order.orderNo }}</span>
              <span class="status-badge" :class="statusMeta(order.status).cls">
                {{ statusMeta(order.status).text }}
              </span>
              <span v-if="order.poNumber" class="po-tag">PO: {{ order.poNumber }}</span>
            </div>
            <span class="order-date">Placed: {{ order.submittedAt }}</span>
          </div>

          <div class="order-meta-grid">
            <div>
              <span class="meta-label">Company</span>
              <div class="meta-val">{{ order.companyName }} ({{ order.taxId }})</div>
            </div>
            <div>
              <span class="meta-label">Shipping Method</span>
              <div class="meta-val">{{ order.shippingTitle }}</div>
            </div>
            <div>
              <span class="meta-label">Payment Method</span>
              <div class="meta-val">{{ order.paymentTitle }}</div>
            </div>
            <div class="amount-col">
              <span class="meta-label">Total (incl. tax · {{ order.totalBoxes }} {{ order.totalBoxes === 1 ? 'case' : 'cases' }})</span>
              <div class="order-total">{{ formatTWD(order.grandTotal) }}</div>
            </div>
          </div>

          <div class="order-card-actions">
            <button type="button" class="ghost-btn" @click="toggleDetail(order.orderNo)">
              {{
                expandedOrderNo === order.orderNo
                  ? 'Hide Line Items ▲'
                  : `View Line Items (${order.items.length} ${order.items.length === 1 ? 'item' : 'items'}) ▼`
              }}
            </button>

            <button type="button" class="reorder-btn" @click="handleReorder(order)">
              {{ reorderedOrderNo === order.orderNo ? '✓ Added to Cart' : 'Reorder Full Order' }}
            </button>
          </div>

          <div v-if="expandedOrderNo === order.orderNo" class="detail-panel">
            <div v-for="item in order.items" :key="item.id" class="detail-row">
              <div class="detail-main">
                <span
                  class="temp-badge"
                  :class="item.tempZone === 'ambient' ? 'temp-ambient' : 'temp-cold'"
                >
                  {{ getTempLabel(item) }}
                </span>
                <strong>{{ item.name }}</strong>
                <span class="detail-sku">{{ item.sku }}</span>
              </div>
              <div class="detail-qty">
                {{ item.qty }} {{ item.qty === 1 ? 'case' : 'cases' }} × {{ formatTWD(item.unitPrice) }}
              </div>
              <div class="detail-subtotal">{{ formatTWD(item.unitPrice * item.qty) }}</div>
            </div>
          </div>
        </article>
      </div>
    </template>
  </main>
</template>

<style scoped>
.orders-container {
  max-width: 1120px;
  margin: 24px auto 0;
  padding: 0 24px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.orders-header-card,
.order-card,
.empty-orders,
.login-gate-card {
  background: #ffffff;
  border-radius: 10px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
}

.login-gate-card {
  padding: 40px 28px;
  text-align: center;
  border: 1px solid #e2e8f0;
  max-width: 620px;
  margin: 16px auto 0;
  width: 100%;
}

.gate-tag {
  display: inline-block;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.6px;
  color: #0f3d7a;
  background: #eef6ff;
  border: 1px solid #bfdbfe;
  padding: 4px 10px;
  border-radius: 999px;
  margin-bottom: 14px;
}

.gate-heading {
  margin: 0 0 10px;
  font-size: 20px;
  font-weight: 800;
  color: #0f172a;
}

.gate-desc {
  margin: 0 auto 22px;
  max-width: 480px;
  font-size: 14px;
  line-height: 1.6;
  color: #64748b;
}

.gate-actions {
  display: flex;
  justify-content: center;
  flex-wrap: wrap;
  gap: 10px;
}

.gate-primary-btn {
  background: #0073e9;
  color: #ffffff;
  border: none;
  border-radius: 7px;
  padding: 10px 18px;
  font-size: 13px;
  font-weight: 700;
  cursor: pointer;
}

.gate-primary-btn:hover {
  background: #005bb8;
}

.orders-header-card {
  padding: 20px 24px;
}

.orders-header-top {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 14px;
  margin-bottom: 16px;
}

.orders-heading {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
}

.orders-sub {
  margin: 4px 0 0;
  font-size: 13px;
  color: #64748b;
}

.header-actions {
  display: flex;
  gap: 10px;
}

.filter-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.filter-pill {
  border: 1px solid #cbd5e1;
  background: #f8fafc;
  color: #334155;
  font-size: 12px;
  font-weight: 600;
  padding: 6px 12px;
  border-radius: 999px;
  cursor: pointer;
}

.filter-pill.active {
  background: #0073e9;
  border-color: #0073e9;
  color: #ffffff;
}

.order-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.order-card {
  padding: 20px 24px;
  border: 1px solid #e2e8f0;
}

.order-card-top {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  padding-bottom: 12px;
  border-bottom: 1px solid #f1f5f9;
}

.order-id-group {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.order-no {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 15px;
  font-weight: 800;
  color: #0f3d7a;
}

.status-badge {
  font-size: 12px;
  font-weight: 700;
  padding: 3px 10px;
  border-radius: 999px;
}

.st-pending {
  background: #fef3c7;
  color: #b45309;
}

.st-paid {
  background: #dcfce7;
  color: #15803d;
}

.st-shipped {
  background: #e0f2fe;
  color: #0369a1;
}

.po-tag {
  font-size: 12px;
  color: #475569;
  background: #f1f5f9;
  padding: 3px 8px;
  border-radius: 4px;
}

.order-date {
  font-size: 12px;
  color: #64748b;
}

.order-meta-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  padding: 14px 0;
}

.meta-label {
  display: block;
  font-size: 11px;
  color: #64748b;
  margin-bottom: 3px;
}

.meta-val {
  font-size: 13px;
  font-weight: 600;
  color: #1e293b;
  line-height: 1.4;
}

.amount-col {
  text-align: right;
}

.order-total {
  font-size: 17px;
  font-weight: 800;
  color: #e31837;
}

.order-card-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  padding-top: 10px;
  border-top: 1px solid #f8fafc;
}

.ghost-btn {
  background: none;
  border: none;
  color: #0073e9;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  padding: 4px 0;
}

.reorder-btn {
  background: #0073e9;
  color: #ffffff;
  border: none;
  border-radius: 7px;
  padding: 8px 14px;
  font-size: 13px;
  font-weight: 700;
  cursor: pointer;
}

.reorder-btn:hover {
  background: #005bb8;
}

.primary-btn {
  background: #0f3d7a;
  color: #ffffff;
  border: none;
  border-radius: 7px;
  padding: 9px 14px;
  font-size: 13px;
  font-weight: 700;
  cursor: pointer;
}

.secondary-btn {
  background: #ffffff;
  color: #334155;
  border: 1px solid #cbd5e1;
  border-radius: 7px;
  padding: 9px 14px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}

.detail-panel {
  margin-top: 14px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 12px 14px;
}

.detail-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto auto;
  gap: 12px;
  align-items: center;
  padding: 8px 0;
  border-bottom: 1px solid #e2e8f0;
  font-size: 13px;
}

.detail-row:last-child {
  border-bottom: none;
}

.detail-main {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.temp-badge {
  font-size: 11px;
  font-weight: 700;
  padding: 2px 7px;
  border-radius: 4px;
}

.temp-ambient {
  background: #e2e8f0;
  color: #334155;
}

.temp-cold {
  background: #e0f2fe;
  color: #0369a1;
}

.detail-sku {
  font-size: 12px;
  color: #64748b;
}

.detail-qty {
  color: #475569;
  white-space: nowrap;
}

.detail-subtotal {
  font-weight: 700;
  color: #0f172a;
  white-space: nowrap;
}

.empty-orders {
  padding: 36px;
  text-align: center;
  color: #64748b;
  font-size: 14px;
}

@media (max-width: 860px) {
  .order-meta-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .amount-col {
    text-align: left;
  }
}

@media (max-width: 600px) {
  .order-meta-grid {
    grid-template-columns: 1fr;
  }

  .detail-row {
    grid-template-columns: 1fr;
  }
}
</style>