<script setup>
import { computed, onMounted, ref } from 'vue'

import { api } from '../api'
import { dateTime } from '../format'

const data = ref(null)
const error = ref('')
const message = ref('')
const lowOnly = ref(true)
const busyId = ref(null)
// 各商品輸入中的叫貨箱數
const drafts = ref({})

const items = computed(() =>
  (data.value?.items || []).filter((i) => !lowOnly.value || i.is_low || i.open_request)
)

async function load() {
  data.value = await api.stock()
  drafts.value = Object.fromEntries(data.value.items.map((i) => [i.product_id, i.restock_qty]))
}

async function run(item, action) {
  busyId.value = item.product_id
  error.value = ''
  message.value = ''
  try {
    message.value = await action()
    await load()
  } catch (e) {
    error.value = e.message
  } finally {
    busyId.value = null
  }
}

const isValid = (v) => Number.isInteger(v) && v >= 1 && v <= 1000

const saveQty = (item) =>
  run(item, async () => {
    const r = await api.setRestockQty(item.product_id, drafts.value[item.product_id])
    return `${item.product_name} 的叫貨箱數已設為 ${r.restock_qty} 箱`
  })

const requestSupply = (item) =>
  run(item, async () => {
    const r = await api.requestSupply(item.product_id)
    return `已向 ${item.supplier_name} 叫貨：${item.product_name} ${r.quantity} 箱`
  })

const receive = (item) =>
  run(item, async () => {
    const r = await api.receiveSupply(item.open_request.request_id)
    let text = `${item.product_name} 到貨 ${r.received_qty} 箱，目前庫存 ${r.units_in_stock} 箱`
    if (r.allocated.length) {
      text += `；已補給訂單 ${r.allocated.map((a) => `#${a.order_id}（${a.quantity} 箱）`).join('、')}`
    }
    if (r.next_request) text += `；庫存仍不足，已再叫貨 ${r.next_request.quantity} 箱`
    return text
  })

onMounted(async () => {
  try {
    await load()
  } catch (e) {
    error.value = e.message
  }
})
</script>

<template>
  <div class="d-flex flex-wrap justify-content-between align-items-end gap-2 mb-3">
    <div>
      <h1 class="h3 mb-0">庫存與叫貨</h1>
      <div v-if="data" class="text-secondary">
        B2B 下單後庫存低於 {{ data.low_stock }} 箱時，會自動向供應商叫貨設定的箱數
      </div>
    </div>
    <div class="form-check form-switch">
      <input id="low-only" v-model="lowOnly" class="form-check-input" type="checkbox" />
      <label class="form-check-label" for="low-only">只看低庫存與叫貨中</label>
    </div>
  </div>

  <div v-if="error" class="alert alert-danger">{{ error }}</div>
  <div v-if="message" class="alert alert-success">{{ message }}</div>

  <div class="card shadow-sm">
    <div class="table-responsive">
      <table class="table align-middle mb-0">
        <thead class="table-light">
          <tr>
            <th>商品</th>
            <th>供應商</th>
            <th class="text-end">庫存（箱）</th>
            <th>叫貨箱數</th>
            <th>叫貨狀態</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="!data && !error">
            <td colspan="6" class="text-center text-secondary py-4">載入中…</td>
          </tr>
          <tr v-else-if="data && !items.length">
            <td colspan="6" class="text-center text-secondary py-4">目前沒有低庫存商品</td>
          </tr>
          <tr v-for="item in items" :key="item.product_id">
            <td>{{ item.product_name }}</td>
            <td class="small">
              {{ item.supplier_name || '—' }}
              <div class="text-secondary">{{ item.supplier_phone }}</div>
            </td>
            <td class="text-end" :class="{ 'shortage-text': item.is_low }">{{ item.units_in_stock }}</td>
            <td>
              <div class="input-group input-group-sm" style="width: 9rem">
                <input
                  v-model.number="drafts[item.product_id]"
                  type="number"
                  min="1"
                  max="1000"
                  class="form-control"
                  :aria-label="`${item.product_name} 叫貨箱數`"
                />
                <button
                  class="btn btn-outline-primary"
                  :disabled="busyId !== null || !isValid(drafts[item.product_id]) || drafts[item.product_id] === item.restock_qty"
                  @click="saveQty(item)"
                >
                  儲存
                </button>
              </div>
            </td>
            <td class="small">
              <template v-if="item.open_request">
                <span class="badge text-bg-warning">叫貨中 {{ item.open_request.quantity }} 箱</span>
                <div class="text-secondary">{{ dateTime(item.open_request.created_at) }}</div>
              </template>
              <span v-else class="text-secondary">—</span>
            </td>
            <td class="text-end">
              <button
                v-if="item.open_request"
                class="btn btn-sm btn-success"
                :disabled="busyId !== null"
                @click="receive(item)"
              >
                到貨入庫
              </button>
              <button
                v-else-if="item.is_low && item.supplier_name"
                class="btn btn-sm btn-danger"
                :disabled="busyId !== null"
                @click="requestSupply(item)"
              >
                叫貨 {{ item.restock_qty }} 箱
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
