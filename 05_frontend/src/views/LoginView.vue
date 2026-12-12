<script setup>
import { ref } from 'vue'
import { counties } from '../data/counties'

const emit = defineEmits(['login-success'])

// Auth mode: 'existing' (Existing Enterprise Login) | 'register' (First-Time Buyer · Tax ID Onboarding)
const authMode = ref('existing')

// Step: 'email' (Enter Work Email) | 'otp' (Enter OTP & Company Info)
const step = ref('email')

const email = ref('buyer@northwind-dining.com.tw')
const otpCode = ref('')
const sentDemoOtp = ref('')
const errorMsg = ref('')

// First-time buyer onboarding form
const onboardingForm = ref({
  companyName: '',
  taxId: '',
  contactName: '',
  phone: '',
  territoryId: '',
  address: ''
})

// Default preset enterprise account
const presetAccount = {
  email: 'buyer@northwind-dining.com.tw',
  companyName: 'Northwind Dining Group Co., Ltd.',
  taxId: '24581930',
  contactName: 'Lin Procurement',
  phone: '02-2700-8899',
  territoryId: 'TW-TPE',
  address: '7F, No. 188, Sec. 4, Xinyi Rd., Da’an Dist., Taipei City'
}

function sendOtp() {
  errorMsg.value = ''
  const cleanEmail = email.value.trim()
  if (!cleanEmail || !cleanEmail.includes('@')) {
    errorMsg.value = 'Please enter a valid corporate email address.'
    return
  }
  sentDemoOtp.value = '842910'
  otpCode.value = '842910'
  step.value = 'otp'
}

function handleVerifyAndEnter() {
  errorMsg.value = ''
  const cleanOtp = otpCode.value.trim()
  if (!/^\d{6}$/.test(cleanOtp)) {
    errorMsg.value = 'Please enter a 6-digit verification code.'
    return
  }

  if (authMode.value === 'existing') {
    emit('login-success', {
      ...presetAccount,
      email: email.value.trim()
    })
    return
  }

  // First-time onboarding validation
  const company = onboardingForm.value.companyName.trim()
  const tax = onboardingForm.value.taxId.trim()
  const contact = onboardingForm.value.contactName.trim()
  const phone = onboardingForm.value.phone.trim()
  const territoryId = onboardingForm.value.territoryId
  const addr = onboardingForm.value.address.trim()

  if (!company || !tax || !contact || !phone || !territoryId || !addr) {
    errorMsg.value = 'Please complete company name, tax ID, buyer contact, phone, delivery county, and address.'
    return
  }
  if (!/^\d{8}$/.test(tax)) {
    errorMsg.value = 'Tax ID must be an 8-digit number.'
    return
  }

  emit('login-success', {
    email: email.value.trim(),
    companyName: company,
    taxId: tax,
    contactName: contact,
    phone,
    territoryId,
    address: addr
  })
}

function switchMode(mode) {
  authMode.value = mode
  step.value = 'email'
  errorMsg.value = ''
  sentDemoOtp.value = ''
  if (mode === 'register') {
    email.value = ''
    otpCode.value = ''
  } else {
    email.value = presetAccount.email
  }
}
</script>

<template>
  <main class="login-page-container">
    <div class="login-layout">
      <!-- Left: B2B Portal Overview Card -->
      <section class="brand-panel">
        <span class="panel-tag">NORTHWIND B2B ENTERPRISE PORTAL</span>
        <h2 class="panel-heading">Wholesale Case Ordering Built for Restaurants, Stores & Central Kitchens</h2>
        <p class="panel-desc">
          Link your company Tax ID to unlock wholesale case pricing, temperature-zone freight estimates, triplicate e-invoices, and procurement statements.
        </p>

        <ul class="feature-list">
          <li>
            <strong>Passwordless Login · Email OTP</strong>
            <span>Sign in quickly with a one-time verification code sent to your work email.</span>
          </li>
          <li>
            <strong>Auto-Filled Tax ID & Receiving Window</strong>
            <span>Save buyer title, Tax ID, and dock/receiving address once during onboarding to skip repetitive checkout entry.</span>
          </li>
          <li>
            <strong>Multi-Zone Freight & Flexible Settlement</strong>
            <span>Supports ambient commercial freight, express dispatch, cold-chain delivery, third-party gateways, and virtual accounts.</span>
          </li>
        </ul>
      </section>

      <!-- Right: Sign-In / Tax ID Onboarding Card -->
      <section class="auth-card">
        <div class="mode-tabs">
          <button
            type="button"
            class="mode-tab"
            :class="{ active: authMode === 'existing' }"
            @click="switchMode('existing')"
          >
            Existing Account Sign In
          </button>
          <button
            type="button"
            class="mode-tab"
            :class="{ active: authMode === 'register' }"
            @click="switchMode('register')"
          >
            New Buyer · Tax ID Setup
          </button>
        </div>

        <div v-if="errorMsg" class="error-banner">
          {{ errorMsg }}
        </div>

        <!-- Step 1: Enter Corporate Email -->
        <div v-if="step === 'email'" class="form-stack">
          <div class="field-group">
            <label>Corporate Email <span class="req">*</span></label>
            <input
              v-model="email"
              type="email"
              placeholder="name@company.com.tw"
              @keyup.enter="sendOtp"
            />
          </div>

          <p class="helper-note">
            {{
              authMode === 'existing'
                ? 'We will send a 6-digit one-time sign-in code to your work email.'
                : 'After verifying your email, you will enter your company name and 8-digit Tax ID to activate B2B ordering.'
            }}
          </p>

          <button type="button" class="primary-btn full" @click="sendOtp">
            Send 6-Digit Sign-In Code
          </button>
        </div>

        <!-- Step 2: Enter OTP (and Tax ID Onboarding Info for New Buyers) -->
        <div v-else class="form-stack">
          <div class="otp-sent-box">
            <div>
              Verification code sent to <strong>{{ email }}</strong>
            </div>
            <button type="button" class="text-link" @click="step = 'email'">Change Email</button>
          </div>

          <div class="demo-otp-hint">
            Demo preview code: <strong>{{ sentDemoOtp }}</strong> (auto-filled)
          </div>

          <div class="field-group">
            <label>6-Digit One-Time Code <span class="req">*</span></label>
            <input
              v-model="otpCode"
              type="text"
              maxlength="6"
              placeholder="Enter 6 digits"
            />
          </div>

          <template v-if="authMode === 'register'">
            <hr class="sub-divider" />
            <div class="sub-title">Buyer Entity & Default Delivery Details</div>

            <div class="field-group">
              <label>Company Name (Legal Buyer Title) <span class="req">*</span></label>
              <input
                v-model="onboardingForm.companyName"
                type="text"
                placeholder="e.g., Good Harvest Dining Co., Ltd."
              />
            </div>

            <div class="two-col">
              <div class="field-group">
                <label>Tax ID (8 Digits) <span class="req">*</span></label>
                <input
                  v-model="onboardingForm.taxId"
                  type="text"
                  maxlength="8"
                  placeholder="12345678"
                />
              </div>

              <div class="field-group">
                <label>Buyer Contact <span class="req">*</span></label>
                <input
                  v-model="onboardingForm.contactName"
                  type="text"
                  placeholder="Alex Wang"
                />
              </div>
            </div>

            <div class="field-group">
              <label>Phone Number <span class="req">*</span></label>
              <input
                v-model="onboardingForm.phone"
                type="text"
                placeholder="02-2345-6789"
              />
            </div>

            <div class="field-group">
              <label>Delivery County / City <span class="req">*</span></label>
              <select v-model="onboardingForm.territoryId">
                <option value="" disabled>Select county / city</option>
                <option v-for="c in counties" :key="c.id" :value="c.id">{{ c.name }}</option>
              </select>
            </div>

            <div class="field-group">
              <label>Default Delivery Address <span class="req">*</span></label>
              <input
                v-model="onboardingForm.address"
                type="text"
                placeholder="Enter store, warehouse, or office address"
              />
            </div>
          </template>

          <button type="button" class="primary-btn full" @click="handleVerifyAndEnter">
            {{ authMode === 'existing' ? 'Verify & Enter Catalog' : 'Complete Tax ID Setup & Enter Catalog' }}
          </button>
        </div>
      </section>
    </div>
  </main>
</template>

<style scoped>
.login-page-container {
  max-width: 1080px;
  margin: 32px auto 0;
  padding: 0 24px;
}

.login-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr);
  gap: 24px;
  align-items: stretch;
}

.brand-panel {
  background: linear-gradient(145deg, #0f3d7a 0%, #0a2954 100%);
  color: #ffffff;
  border-radius: 12px;
  padding: 32px;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.panel-tag {
  align-self: flex-start;
  background: rgba(255, 255, 255, 0.16);
  border: 1px solid rgba(255, 255, 255, 0.28);
  font-size: 12px;
  font-weight: 700;
  padding: 4px 10px;
  border-radius: 999px;
  margin-bottom: 16px;
}

.panel-heading {
  margin: 0 0 12px;
  font-size: 22px;
  font-weight: 800;
  line-height: 1.4;
}

.panel-desc {
  margin: 0 0 24px;
  font-size: 14px;
  color: #dbeafe;
  line-height: 1.65;
}

.feature-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.feature-list li {
  background: rgba(255, 255, 255, 0.08);
  border-radius: 8px;
  padding: 12px 14px;
}

.feature-list strong {
  display: block;
  font-size: 14px;
  margin-bottom: 3px;
}

.feature-list span {
  font-size: 12px;
  color: #cbd5e1;
  line-height: 1.5;
}

.auth-card {
  background: #ffffff;
  border-radius: 12px;
  padding: 28px;
  box-shadow: 0 2px 10px rgba(15, 23, 42, 0.07);
  border: 1px solid #e2e8f0;
}

.mode-tabs {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  background: #f1f5f9;
  padding: 4px;
  border-radius: 8px;
  margin-bottom: 20px;
}

.mode-tab {
  border: none;
  background: transparent;
  padding: 9px 10px;
  border-radius: 6px;
  font-size: 13px;
  font-weight: 600;
  color: #475569;
  cursor: pointer;
}

.mode-tab.active {
  background: #ffffff;
  color: #0073e9;
  font-weight: 700;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.08);
}

.error-banner {
  background: #fef2f2;
  border: 1px solid #fecaca;
  color: #b91c1c;
  border-radius: 8px;
  padding: 10px 12px;
  font-size: 13px;
  font-weight: 600;
  margin-bottom: 14px;
}

.form-stack {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.field-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.field-group label {
  font-size: 13px;
  font-weight: 600;
  color: #334155;
}

.req {
  color: #e31837;
}

.field-group input,
.field-group select {
  height: 38px;
  padding: 0 12px;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  font-size: 14px;
}

.field-group input:focus,
.field-group select:focus {
  outline: none;
  border-color: #0073e9;
}

.two-col {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.helper-note {
  margin: 0;
  font-size: 12px;
  color: #64748b;
  line-height: 1.5;
}

.otp-sent-box {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 10px 12px;
  font-size: 13px;
}

.text-link {
  background: none;
  border: none;
  color: #0073e9;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  text-decoration: underline;
  white-space: nowrap;
}

.demo-otp-hint {
  background: #eef6ff;
  border: 1px solid #bfdbfe;
  color: #1e40af;
  border-radius: 6px;
  padding: 8px 12px;
  font-size: 12px;
}

.sub-divider {
  border: none;
  border-top: 1px solid #e2e8f0;
  margin: 4px 0;
}

.sub-title {
  font-size: 14px;
  font-weight: 700;
  color: #0f3d7a;
}

.primary-btn {
  background: #0073e9;
  color: #ffffff;
  border: none;
  border-radius: 8px;
  padding: 12px 16px;
  font-size: 14px;
  font-weight: 700;
  cursor: pointer;
}

.primary-btn:hover {
  background: #005bb8;
}

.full {
  width: 100%;
}

@media (max-width: 860px) {
  .login-layout {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 520px) {
  .two-col {
    grid-template-columns: 1fr;
  }
}
</style>