<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { api } from '../api'
import { setSession } from '../session'

const route = useRoute()
const router = useRouter()

const employeeId = ref('')
const password = ref('')
const loading = ref(false)
const error = ref(route.query.expired ? '登入已逾時，請重新登入' : '')

async function submit() {
  error.value = ''
  if (!employeeId.value || !password.value) {
    error.value = '請輸入員工編號與密碼'
    return
  }
  loading.value = true
  try {
    const res = await api.login(employeeId.value, password.value)
    setSession(res)
    if (res.must_change_password) {
      router.replace({ name: 'change-password' })
    } else {
      router.replace(route.query.redirect || { name: 'dashboard' })
    }
  } catch (e) {
    error.value = e.message
    password.value = ''
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-wrapper d-flex align-items-center justify-content-center">
    <div class="card shadow-sm" style="width: 100%; max-width: 400px">
      <div class="card-body p-4">
        <h1 class="h4 mb-1">Northwind 員工後台</h1>
        <p class="text-secondary small mb-4">查看轄區與承辦訂單、處理缺貨補貨</p>

        <div v-if="error" class="alert alert-danger py-2" role="alert">{{ error }}</div>

        <form @submit.prevent="submit" novalidate>
          <div class="mb-3">
            <label for="employee-id" class="form-label">員工編號</label>
            <input
              id="employee-id"
              v-model.trim="employeeId"
              type="number"
              min="1"
              class="form-control"
              placeholder="例如 1"
              autocomplete="username"
              autofocus
            />
          </div>
          <div class="mb-3">
            <label for="password" class="form-label">密碼</label>
            <input
              id="password"
              v-model="password"
              type="password"
              class="form-control"
              autocomplete="current-password"
            />
            <div class="form-text">首次登入請輸入出生年月日（YYYYMMDD，例如 19481208）</div>
          </div>
          <button type="submit" class="btn btn-primary w-100" :disabled="loading">
            <span v-if="loading" class="spinner-border spinner-border-sm me-1"></span>
            登入
          </button>
        </form>
        <p class="text-secondary small mt-3 mb-0">連續輸入錯誤 5 次，帳號將暫時鎖定 15 分鐘。</p>
      </div>
    </div>
  </div>
</template>
