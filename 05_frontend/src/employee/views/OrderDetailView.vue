<script setup>
import { computed, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import { api } from '../api'
import { date, dateTime, money, percent, statusLabel } from '../format'

const props = defineProps({ id: { type: String, required: true } })
const router = useRouter()

const order = ref(null)
const error = ref('')
const selected = ref([])
const sending = ref(false)
const result = ref(null)

const notifiable = computed(() =>
  (order.value?.items || []).filter((i) => i.is_shortage && !i.notified_at && i.supplier),
)

async function load() {
  error.value = ''
  try {
    order.value = await api.order(props.id)
    selected.value = notifiable.value.map((i) => i.product_id)
  } catch (e) {
    order.value = null
    error.value = e.message
  }
}

// 補貨視窗：各商品的補貨數量 X，不可少於所有未出貨訂單的總缺貨量 A
const dialog = ref(null)
const dialogItems = ref([])
const dialogError = ref('')

const isValidQty = (i) => Number.isInteger(i.qty) && i.qty >= i.min && i.qty <= 10000
const canSend = computed(() => dialogItems.value.length > 0 && dialogItems.value.every(isValidQty))

async function openRestockDialog() {
  const ids = [...selected.value]
  if (!ids.length) return
  result.value = null
  dialogError.value = ''
  // 重新讀取，避免其他訂單剛進來時顯示舊的缺貨量
  await load()
  dialogItems.value = notifiable.value
    .filter((i) => ids.includes(i.product_id))
    .map((i) => ({
      product_id: i.product_id,
      product_name: i.product_name,
      supplier: i.supplier.company_name,
      shortfall: i.shortfall_qty,
      min: i.total_shortage_qty,
      ordered: i.open_request_qty,
      qty: Math.max(i.total_shortage_qty, i.restock_qty, i.open_request_qty ?? 0),
    }))
  selected.value = dialogItems.value.map((i) => i.product_id)
  if (dialogItems.value.length) dialog.value.showModal()
}

async function sendRestock() {
  if (!canSend.value) return
  sending.value = true
  dialogError.value = ''
  try {
    result.value = await api.sendRestock(
      props.id,
      Object.fromEntries(dialogItems.value.map((i) => [i.product_id, i.qty])),
    )
    dialog.value.close()
    await load()
  } catch (e) {
    dialogError.value = e.message
  } finally {
    sending.value = false
  }
}

watch(() => props.id, () => { result.value = null; load() }, { immediate: true })
</script>

<template>
  <button class="btn btn-link px-0 mb-2" @click="router.back()">← 返回</button>

  <div v-if="error" class="alert alert-danger">{{ error }}</div>
  <div v-else-if="!order" class="text-secondary">載入中…</div>

  <template v-else>
    <div class="d-flex flex-wrap align-items-center gap-2 mb-3">
      <h1 class="h3 mb-0 me-2">訂單 #{{ order.order_id }}</h1>
      <span class="badge fs-6" :class="order.status === 'pending' ? 'text-bg-primary' : 'text-bg-success'">
        {{ statusLabel[order.status] }}
      </span>
      <span v-if="order.has_shortage" class="badge fs-6 text-bg-danger">有缺貨商品</span>
      <span v-if="order.is_late" class="badge fs-6 text-bg-warning">逾期出貨</span>
    </div>

    <div class="row g-3 mb-4">
      <div class="col-md-4">
        <div class="card shadow-sm h-100">
          <div class="card-header bg-white fw-semibold">客戶</div>
          <div class="card-body small">
            <div class="fw-semibold fs-6">{{ order.customer.company_name }}</div>
            <div class="text-secondary mb-2">{{ order.customer.customer_id }}</div>
            <div>聯絡人：{{ order.customer.contact_name || '—' }}</div>
            <div>電話：{{ order.customer.phone || '—' }}</div>
            <div>地址：{{ order.customer.address || '—' }}</div>
          </div>
        </div>
      </div>
      <div class="col-md-4">
        <div class="card shadow-sm h-100">
          <div class="card-header bg-white fw-semibold">物流</div>
          <div class="card-body small">
            <div class="fw-semibold fs-6">{{ order.shipper?.company_name || '未指定物流商' }}</div>
            <div class="mb-2">電話：{{ order.shipper?.phone || '—' }}</div>
            <div class="text-secondary">寄送至</div>
            <div>{{ order.shipping.ship_name }}</div>
            <div>
              {{ [order.shipping.address, order.shipping.city, order.shipping.postal_code, order.shipping.country].filter(Boolean).join(', ') }}
            </div>
          </div>
        </div>
      </div>
      <div class="col-md-4">
        <div class="card shadow-sm h-100">
          <div class="card-header bg-white fw-semibold">物流歷程</div>
          <div class="card-body small">
            <ul class="timeline">
              <li v-for="step in order.timeline" :key="step.event" :class="{ done: step.done }">
                <div class="fw-semibold">{{ step.event }}</div>
                <div class="text-secondary">{{ date(step.date) }}</div>
              </li>
            </ul>
          </div>
        </div>
      </div>
    </div>

    <div class="card shadow-sm">
      <div class="card-header bg-white d-flex flex-wrap justify-content-between align-items-center gap-2">
        <span class="fw-semibold">訂單明細與庫存</span>
        <button
          v-if="order.status === 'pending' && notifiable.length"
          class="btn btn-danger btn-sm"
          :disabled="!selected.length || sending"
          @click="openRestockDialog"
        >
          通知供應商補貨（{{ selected.length }}）
        </button>
      </div>

      <div v-if="result" class="px-3 pt-3">
        <div v-if="result.error" class="alert alert-danger py-2 mb-0">{{ result.error }}</div>
        <div v-else class="alert alert-success py-2 mb-0">
          已發送 {{ result.created.length }} 筆補貨通知
          <span v-if="result.created.length">：{{ result.created.map((c) => `${c.product_name}${c.supply_qty ? ` ${c.supply_qty} 箱` : ''} → ${c.supplier}`).join('、') }}</span>
          <span v-if="result.sync_status === 'pending'">（目前為備援模式，只記錄通知、尚未叫貨；Neon 恢復後請到「庫存與叫貨」叫貨）</span>
          <RouterLink :to="{ name: 'restock' }" class="ms-2">查看紀錄</RouterLink>
        </div>
      </div>

      <div class="table-responsive">
        <table class="table align-middle mb-0">
          <thead class="table-light">
            <tr>
              <th v-if="order.status === 'pending'" style="width: 2.5rem"></th>
              <th>商品</th>
              <th>供應商</th>
              <th class="text-end">單價</th>
              <th class="text-end">數量</th>
              <th class="text-end">折扣</th>
              <th class="text-end">小計</th>
              <th class="text-end">庫存</th>
              <th class="text-end">已訂購未到貨</th>
              <th class="text-end">缺貨數量</th>
              <th>補貨通知</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in order.items" :key="item.product_id" :class="{ 'table-danger': item.is_shortage }">
              <td v-if="order.status === 'pending'">
                <input
                  v-if="item.is_shortage && !item.notified_at && item.supplier"
                  v-model="selected"
                  class="form-check-input"
                  type="checkbox"
                  :value="item.product_id"
                  :aria-label="`選擇 ${item.product_name}`"
                />
              </td>
              <td>
                {{ item.product_name }}
                <span v-if="item.discontinued" class="badge text-bg-secondary ms-1">已停售</span>
              </td>
              <td class="small">
                {{ item.supplier?.company_name || '—' }}
                <div v-if="item.supplier" class="text-secondary">{{ item.supplier.phone }}</div>
              </td>
              <td class="text-end">{{ money(item.unit_price) }}</td>
              <td class="text-end">
                {{ item.quantity }}
                <div v-if="item.allocated_qty !== null && order.status === 'pending'" class="small text-secondary">已配貨 {{ item.allocated_qty }}</div>
              </td>
              <td class="text-end">{{ percent(item.discount) }}</td>
              <td class="text-end">{{ money(item.line_total) }}</td>
              <td class="text-end" :class="{ 'shortage-text': item.is_shortage }">{{ item.units_in_stock }}</td>
              <td class="text-end">{{ item.units_on_order }}</td>
              <td class="text-end">
                <span v-if="item.is_shortage" class="shortage-text">{{ item.shortfall_qty }}</span>
                <span v-else class="text-secondary">—</span>
              </td>
              <td class="small">
                <span v-if="item.notified_at" class="text-success">已通知<br />{{ dateTime(item.notified_at) }}</span>
                <span v-else-if="item.is_shortage" class="text-danger">尚未通知</span>
                <span v-else class="text-secondary">—</span>
              </td>
            </tr>
          </tbody>
          <tfoot class="table-light">
            <tr>
              <td :colspan="order.status === 'pending' ? 7 : 6" class="text-end">
                商品小計 {{ money(order.totals.subtotal) }}・運費 {{ money(order.totals.freight) }}
              </td>
              <td colspan="4" class="fw-semibold">合計 {{ money(order.totals.total) }}</td>
            </tr>
          </tfoot>
        </table>
      </div>
    </div>

    <dialog ref="dialog" class="restock-dialog" aria-labelledby="restock-title">
      <h2 id="restock-title" class="h5">要向供應商補多少箱？</h2>
      <p class="small text-secondary">
        補貨數量不可少於「所有訂單總缺貨」。多補的部分會顯示在 B2B 目錄，供新訂單使用。
      </p>
      <div v-if="dialogError" class="alert alert-danger py-2">{{ dialogError }}</div>
      <table class="table align-middle">
        <thead>
          <tr>
            <th>商品</th>
            <th class="text-end">此訂單缺貨</th>
            <th class="text-end">所有訂單總缺貨</th>
            <th>補貨數量（箱）</th>
            <th class="text-end">可供新訂單</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="i in dialogItems" :key="i.product_id">
            <td>
              {{ i.product_name }}
              <div class="small text-secondary">{{ i.supplier }}</div>
              <div v-if="i.ordered" class="small text-warning-emphasis">已叫貨 {{ i.ordered }} 箱，送出後改為新數量</div>
            </td>
            <td class="text-end">{{ i.shortfall }}</td>
            <td class="text-end shortage-text">{{ i.min }}</td>
            <td>
              <input
                v-model.number="i.qty"
                type="number"
                :min="i.min"
                max="10000"
                class="form-control form-control-sm"
                :class="{ 'is-invalid': !isValidQty(i) }"
                :aria-label="`${i.product_name} 補貨數量`"
              />
              <div class="invalid-feedback">請輸入 {{ i.min }}～10000 的整數</div>
            </td>
            <td class="text-end">{{ isValidQty(i) ? i.qty - i.min : '—' }}</td>
          </tr>
        </tbody>
      </table>
      <div class="d-flex justify-content-end gap-2">
        <button type="button" class="btn btn-outline-secondary" :disabled="sending" @click="dialog.close()">取消</button>
        <button type="button" class="btn btn-danger" :disabled="!canSend || sending" @click="sendRestock">
          <span v-if="sending" class="spinner-border spinner-border-sm me-1"></span>
          確認補貨
        </button>
      </div>
    </dialog>
  </template>
</template>
