<script setup>
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { api } from '../api'
import { dateTime } from '../format'

const data = ref(null)
const error = ref('')

onMounted(async () => {
  try {
    data.value = await api.restockNotifications()
  } catch (e) {
    error.value = e.message
  }
})
</script>

<template>
  <h1 class="h3 mb-3">補貨通知紀錄</h1>
  <div v-if="error" class="alert alert-danger">{{ error }}</div>

  <div class="card shadow-sm">
    <div class="table-responsive">
      <table class="table align-middle mb-0">
        <thead class="table-light">
          <tr>
            <th>發送時間</th>
            <th>訂單</th>
            <th>商品</th>
            <th>供應商</th>
            <th class="text-end">訂購／庫存／缺貨</th>
            <th>客戶資訊</th>
            <th>同步</th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="!data && !error">
            <td colspan="7" class="text-center text-secondary py-4">載入中…</td>
          </tr>
          <tr v-else-if="data && !data.items.length">
            <td colspan="7" class="text-center text-secondary py-4">
              尚未發出任何補貨通知。到 <RouterLink :to="{ name: 'dashboard', query: { shortage: '1' } }">缺貨訂單</RouterLink> 開始處理。
            </td>
          </tr>
          <tr v-for="n in data?.items" :key="n.notification_id">
            <td class="small text-nowrap">{{ dateTime(n.created_at) }}</td>
            <td><RouterLink :to="{ name: 'order', params: { id: n.order_id } }">#{{ n.order_id }}</RouterLink></td>
            <td>{{ n.product_name }}</td>
            <td class="small">
              {{ n.supplier_name }}
              <div class="text-secondary">{{ n.supplier_phone }}</div>
            </td>
            <td class="text-end text-nowrap">
              {{ n.ordered_qty }} / {{ n.stock_qty }} / <span class="shortage-text">{{ n.shortfall_qty }}</span>
            </td>
            <td class="small">
              <div class="fw-semibold">{{ n.customer_name }}</div>
              <div>{{ n.contact_name }}・{{ n.customer_phone }}</div>
              <div class="text-secondary">{{ n.customer_address }}</div>
            </td>
            <td>
              <span v-if="n.sync_status === 'synced'" class="badge text-bg-success">已同步</span>
              <span v-else class="badge text-bg-warning" title="於備援模式建立，Neon 恢復後回寫">待回寫</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
