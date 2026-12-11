import { reactive } from 'vue'

const STORAGE_KEY = 'northwind_employee_session'

function load() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY)) || {}
  } catch {
    return {}
  }
}

const saved = load()

export const session = reactive({
  token: saved.token || null,
  expiresAt: saved.expiresAt || null,
  employee: saved.employee || null,
  mustChangePassword: Boolean(saved.mustChangePassword),
})

function persist() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(session))
}

export function isLoggedIn() {
  if (!session.token) return false
  if (session.expiresAt && new Date(session.expiresAt) <= new Date()) {
    clearSession()
    return false
  }
  return true
}

export function setSession(loginResponse) {
  session.token = loginResponse.access_token
  session.expiresAt = loginResponse.expires_at
  session.employee = loginResponse.employee
  session.mustChangePassword = loginResponse.must_change_password
  persist()
}

export function markPasswordChanged() {
  session.mustChangePassword = false
  persist()
}

export function clearSession() {
  session.token = null
  session.expiresAt = null
  session.employee = null
  session.mustChangePassword = false
  localStorage.removeItem(STORAGE_KEY)
}
