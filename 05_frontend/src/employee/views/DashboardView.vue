<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { api } from '../api'
import { date, money, statusLabel } from '../format'

const route = useRoute()
const router = useRouter()

const territories = ref(null)
const orders = ref(null)
const loading = ref(false)
const error = ref('')

// 篩選條件放在網址上，從明細頁返回時會保留
const filters = computed(() => ({
  status: route.query.status || 'all',
  shortage_only: route.query.shortage === '1',
  page: Number(route.query.page) || 1,
}))

const statCards = computed(() => {
  const s = orders.value?.summary || {}
  return [
    { key: 'all', label: '全部訂單', value: s.all, cls: 'text-body' },
    { key: 'pending', label: '未出貨', value: s.pending, cls: 'text-primary' },
    { key: 'shipped', label: '已出貨', value: s.shipped, cls: 'text-success' },
    { key: 'shortage', label: '缺貨待補', value: s.shortage, cls: 'text-danger' },
  ]
})

function isActive(key) {
  if (key === 'shortage') return filters.value.shortage_only
  return !filters.value.shortage_only && filters.value.status === key
}

function applyFilter(key) {
  const query = key === 'shortage' ? { shortage: '1' } : key === 'all' ? {} : { status: key }
  router.push({ name: 'dashboard', query })
}

function goPage(page) {
  router.push({ name: 'dashboard', query: { ...route.query, page } })
}

async function loadOrders() {
  loading.value = true
  error.value = ''
  try {
    orders.value = await api.orders({ ...filters.value, page_size: 15 })
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  loadOrders()
  try {
    territories.value = await api.territories()
  } catch (e) {
    error.value = e.message
  }
})

watch(() => route.query, loadOrders)
</script>

<template>
  <div class="d-flex flex-wrap justify-content-between align-items-end mb-3 gap-2">
    <div>
      <h1 class="h3 mb-0">我的轄區與訂單</h1>
      <div v-if="territories" class="text-secondary">
        {{ territories.employee.title }}・負責 {{ territories.territory_count }} 個轄區
      </div>
    </div>
  </div>

  <div v-if="error" class="alert alert-danger">{{ error }}</div>

  <div class="row g-4">
    <!-- 轄區 -->
    <div class="col-lg-3">
      <div class="card shadow-sm">
        <div class="card-header bg-white fw-semibold">我管轄的轄區</div>
        <div class="card-body">
          <div v-if="!territories" class="text-secondary small">載入中…</div>
          <div v-else-if="!territories.regions.length" class="text-secondary small">尚未指派轄區</div>
          <div v-for="region in territories?.regions" :key="region.region_id" class="mb-3">
            <div class="small text-secondary mb-1">{{ region.region_description }} 區</div>
            <div class="d-flex flex-wrap gap-1">
              <span
                v-for="t in region.territories"
                :key="t.territory_id"
                class="badge rounded-pill text-bg-light border"
                :title="`轄區代碼 ${t.territory_id}`"
              >{{ t.territory_description }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 訂單 -->
    <div class="col-lg-9">
      <div class="row g-3 mb-3">
        <div v-for="card in statCards" :key="card.key" class="col-6 col-md-3">
          <div class="card stat-card shadow-sm h-100" :class="{ active: isActive(card.key) }" @click="applyFilter(card.key)">
            <div class="card-body py-3">
              <div class="small text-secondary">{{ card.label }}</div>
              <div class="fs-3 fw-semibold" :class="card.cls">{{ card.value ?? '—' }}</div>
            </div>
          </div>
        </div>
      </div>

      <div class="card shadow-sm">
        <div class="table-responsive">
          <table class="table table-hover align-middle mb-0">
            <thead class="table-light">
              <tr>
                <th>訂單編號</th>
                <th>客戶</th>
                <th>下單日</th>
                <th>要求到貨</th>
                <th>物流商</th>
                <th class="text-end">金額</th>
                <th>狀態</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="loading && !orders">
                <td colspan="7" class="text-center text-secondary py-4">載入中…</td>
              </tr>
              <tr v-else-if="orders && !orders.items.length">
                <td colspan="7" class="text-center text-secondary py-4">沒有符合條件的訂單</td>
              </tr>
              <tr
                v-for="o in orders?.items"
                :key="o.order_id"
                class="clickable-row"
                :class="{ 'table-danger': o.has_shortage }"
                @click="router.push({ name: 'order', params: { id: o.order_id } })"
              >
                <td class="fw-semibold">#{{ o.order_id }}</td>
                <td>
                  {{ o.customer_name }}
                  <div class="small text-secondary">{{ o.customer_id }}・{{ o.item_count }} 項商品</div>
                </td>
                <td>{{ date(o.order_date) }}</td>
                <td>{{ date(o.required_date) }}</td>
                <td>{{ o.shipper_name || '—' }}</td>
                <td class="text-end">{{ money(o.total) }}</td>
                <td>
                  <span class="badge" :class="o.status === 'pending' ? 'text-bg-primary' : 'text-bg-success'">
                    {{ statusLabel[o.status] }}
                  </span>
                  <span v-if="o.has_shortage" class="badge text-bg-danger ms-1">缺貨 {{ o.shortage_count }}</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-if="orders && orders.total_pages > 1" class="card-footer bg-white d-flex justify-content-between align-items-center">
          <span class="small text-secondary">共 {{ orders.total }} 筆・第 {{ orders.page }} / {{ orders.total_pages }} 頁</span>
          <div class="btn-group btn-group-sm">
            <button class="btn btn-outline-secondary" :disabled="orders.page <= 1" @click="goPage(orders.page - 1)">上一頁</button>
            <button class="btn btn-outline-secondary" :disabled="orders.page >= orders.total_pages" @click="goPage(orders.page + 1)">下一頁</button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
