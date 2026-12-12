<script setup>
import { ref, computed } from 'vue'
import { orderHistory, reorderFromOrder, formatTWD } from '../data/mockData'

const emit = defineEmits(['go-cart', 'go-catalog'])

const statusFilter = ref('all')
const expandedOrderNo = ref(orderHistory.value[0]?.orderNo || '')
const reorderedOrderNo = ref('')

const statusTabs = [
  { id: 'all', label: '全部採購單' },
  { id: 'PENDING_PAYMENT', label: '待付款' },
  { id: 'PAID_READY_TO_SHIP', label: '已付款／待出貨' },
  { id: 'SHIPPED', label: '已出貨' }
]

const filteredOrders = computed(() => {
  if (statusFilter.value === 'all') return orderHistory.value
  return orderHistory.value.filter((o) => o.status === statusFilter.value)
})

function statusMeta(status) {
  if (status === 'PENDING_PAYMENT') {
    return { text: '待付款', cls: 'st-pending' }
  }
  if (status === 'PAID_READY_TO_SHIP') {
    return { text: '已付款／待出貨', cls: 'st-paid' }
  }
  return { text: '已出貨', cls: 'st-shipped' }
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
    <section class="orders-header-card">
      <div class="orders-header-top">
        <div>
          <h2 class="orders-heading">歷史採購紀錄與一鍵補貨</h2>
          <p class="orders-sub">
            查看企業歷年採購單、PO 單號、配送與金流狀態，或一鍵將整張採購單加入購物車再次補貨。
          </p>
        </div>
        <div class="header-actions">
          <button type="button" class="secondary-btn" @click="emit('go-catalog')">
            前往採購目錄
          </button>
          <button type="button" class="primary-btn" @click="emit('go-cart')">
            前往採購購物車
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

    <div v-if="filteredOrders.length === 0" class="empty-orders">
      目前此狀態下沒有採購紀錄。
    </div>

    <div v-else class="order-list">
      <article v-for="order in filteredOrders" :key="order.orderNo" class="order-card">
        <div class="order-card-top">
          <div class="order-id-group">
            <span class="order-no">{{ order.orderNo }}</span>
            <span class="status-badge" :class="statusMeta(order.status).cls">
              {{ statusMeta(order.status).text }}
            </span>
            <span v-if="order.poNumber" class="po-tag">PO：{{ order.poNumber }}</span>
          </div>
          <span class="order-date">下單時間：{{ order.submittedAt }}</span>
        </div>

        <div class="order-meta-grid">
          <div>
            <span class="meta-label">採購企業</span>
            <div class="meta-val">{{ order.companyName }}（{{ order.taxId }}）</div>
          </div>
          <div>
            <span class="meta-label">寄送方式</span>
            <div class="meta-val">{{ order.shippingTitle }}</div>
          </div>
          <div>
            <span class="meta-label">支付管道</span>
            <div class="meta-val">{{ order.paymentTitle }}</div>
          </div>
          <div class="amount-col">
            <span class="meta-label">含稅總額（共 {{ order.totalBoxes }} 箱）</span>
            <div class="order-total">{{ formatTWD(order.grandTotal) }}</div>
          </div>
        </div>

        <div class="order-card-actions">
          <button type="button" class="ghost-btn" @click="toggleDetail(order.orderNo)">
            {{ expandedOrderNo === order.orderNo ? '收合商品明細 ▲' : `查看商品明細（${order.items.length} 項） ▼` }}
          </button>

          <button type="button" class="reorder-btn" @click="handleReorder(order)">
            {{ reorderedOrderNo === order.orderNo ? '✓ 已帶入購物車' : '一鍵整單補貨' }}
          </button>
        </div>

        <div v-if="expandedOrderNo === order.orderNo" class="detail-panel">
          <div v-for="item in order.items" :key="item.id" class="detail-row">
            <div class="detail-main">
              <span
                class="temp-badge"
                :class="item.tempZone === 'ambient' ? 'temp-ambient' : 'temp-cold'"
              >
                {{ item.tempLabel }}
              </span>
              <strong>{{ item.name }}</strong>
              <span class="detail-sku">{{ item.sku }}</span>
            </div>
            <div class="detail-qty">{{ item.qty }} 箱 × {{ formatTWD(item.unitPrice) }}</div>
            <div class="detail-subtotal">{{ formatTWD(item.unitPrice * item.qty) }}</div>
          </div>
        </div>
      </article>
    </div>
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
.empty-orders {
  background: #ffffff;
  border-radius: 10px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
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