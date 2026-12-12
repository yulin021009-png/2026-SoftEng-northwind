<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink, RouterView, useRouter } from 'vue-router'

import { api } from './api'
import { clearSession, session } from './session'

const router = useRouter()
const health = ref(null)
let timer = null

const showNav = computed(() => Boolean(session.token) && !session.mustChangePassword)

const healthBadge = computed(() => {
  if (!health.value) return { cls: 'text-bg-secondary', text: '檢查中…', title: '' }
  const h = health.value
  const synced = h.sqlite.last_sync_at ? new Date(h.sqlite.last_sync_at).toLocaleString('zh-TW', { hour12: false }) : '尚未同步'
  const title = `SQLite 最後同步：${synced}`
  if (h.status === 'ok') return { cls: 'text-bg-success', text: `資料庫：${h.active_database === 'neon' ? 'Neon' : 'SQLite'}`, title }
  if (h.status === 'degraded') return { cls: 'text-bg-warning', text: '備援模式：SQLite', title }
  return { cls: 'text-bg-danger', text: '資料庫離線', title }
})

async function refreshHealth() {
  try {
    health.value = await api.health()
  } catch {
    health.value = { status: 'down', active_database: '-', sqlite: {} }
  }
}

function logout() {
  clearSession()
  router.push({ name: 'login' })
}

function onUnauthorized() {
  router.push({ name: 'login', query: { expired: '1' } })
}

onMounted(() => {
  refreshHealth()
  timer = setInterval(refreshHealth, 60_000)
  window.addEventListener('employee:unauthorized', onUnauthorized)
})

onBeforeUnmount(() => {
  clearInterval(timer)
  window.removeEventListener('employee:unauthorized', onUnauthorized)
})
</script>

<template>
  <nav v-if="showNav" class="navbar navbar-expand-md navbar-dark bg-dark mb-4">
    <div class="container">
      <RouterLink class="navbar-brand fw-semibold" :to="{ name: 'dashboard' }">Northwind 員工後台</RouterLink>
      <div class="navbar-nav me-auto">
        <RouterLink class="nav-link" active-class="active" exact-active-class="active" :to="{ name: 'dashboard' }">我的訂單</RouterLink>
        <RouterLink class="nav-link" active-class="active" :to="{ name: 'restock' }">補貨紀錄</RouterLink>
        <RouterLink class="nav-link" active-class="active" :to="{ name: 'stock' }">庫存與叫貨</RouterLink>
      </div>
      <div class="d-flex align-items-center gap-3">
        <span class="badge" :class="healthBadge.cls" :title="healthBadge.title">{{ healthBadge.text }}</span>
        <span class="text-light small">
          {{ session.employee?.first_name }} {{ session.employee?.last_name }}
          <span class="text-secondary">#{{ session.employee?.employee_id }}</span>
        </span>
        <RouterLink class="btn btn-sm btn-outline-light" :to="{ name: 'change-password' }">變更密碼</RouterLink>
        <button class="btn btn-sm btn-light" @click="logout">登出</button>
      </div>
    </div>
  </nav>

  <main class="container pb-5" :class="{ 'pt-3': !showNav }">
    <div v-if="health && health.status === 'degraded' && showNav" class="alert alert-warning py-2">
      Neon 主資料庫目前無法連線，系統已切換到 SQLite 備援；此期間發出的補貨通知會在 Neon 恢復後自動回寫。
    </div>
    <RouterView />
  </main>
</template>
