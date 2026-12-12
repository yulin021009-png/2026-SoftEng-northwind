<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'

import { api } from '../api'
import { clearSession, markPasswordChanged, session } from '../session'

const router = useRouter()
const forced = session.mustChangePassword

const oldPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const loading = ref(false)
const error = ref('')
const success = ref('')

async function submit() {
  error.value = ''
  success.value = ''
  if (newPassword.value.length < 8) {
    error.value = '新密碼至少需要 8 個字元'
    return
  }
  if (newPassword.value !== confirmPassword.value) {
    error.value = '兩次輸入的新密碼不一致'
    return
  }
  loading.value = true
  try {
    await api.changePassword(oldPassword.value, newPassword.value)
    markPasswordChanged()
    if (forced) {
      router.replace({ name: 'dashboard' })
    } else {
      success.value = '密碼已更新'
      oldPassword.value = newPassword.value = confirmPassword.value = ''
    }
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

function logout() {
  clearSession()
  router.push({ name: 'login' })
}
</script>

<template>
  <div class="row justify-content-center">
    <div class="col-md-6 col-lg-5">
      <div class="card shadow-sm" :class="{ 'mt-5': forced }">
        <div class="card-body p-4">
          <h1 class="h4 mb-3">變更密碼</h1>
          <div v-if="forced" class="alert alert-info py-2">
            {{ session.employee?.first_name }} 您好，這是您第一次登入，請先設定新密碼才能使用系統。
          </div>
          <div v-if="error" class="alert alert-danger py-2">{{ error }}</div>
          <div v-if="success" class="alert alert-success py-2">{{ success }}</div>

          <form @submit.prevent="submit">
            <div class="mb-3">
              <label class="form-label" for="old-pw">目前密碼</label>
              <input id="old-pw" v-model="oldPassword" type="password" class="form-control" autocomplete="current-password" required />
              <div v-if="forced" class="form-text">即您的出生年月日（YYYYMMDD）</div>
            </div>
            <div class="mb-3">
              <label class="form-label" for="new-pw">新密碼</label>
              <input id="new-pw" v-model="newPassword" type="password" class="form-control" autocomplete="new-password" required />
              <div class="form-text">至少 8 個字元，不可與生日相同</div>
            </div>
            <div class="mb-4">
              <label class="form-label" for="confirm-pw">再次輸入新密碼</label>
              <input id="confirm-pw" v-model="confirmPassword" type="password" class="form-control" autocomplete="new-password" required />
            </div>
            <button type="submit" class="btn btn-primary w-100" :disabled="loading">
              <span v-if="loading" class="spinner-border spinner-border-sm me-1"></span>
              更新密碼
            </button>
          </form>
          <button v-if="forced" class="btn btn-link w-100 mt-2" @click="logout">改用其他帳號登入</button>
        </div>
      </div>
    </div>
  </div>
</template>
