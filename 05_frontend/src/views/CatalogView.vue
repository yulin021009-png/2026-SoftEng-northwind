<script setup>
import { ref, computed, onMounted } from 'vue'
import { fetchProducts } from '../api/client'
import {
  cartItems,
  addProductToCart,
  formatTWD,
  maxOverStock
} from '../data/mockData'
import RepContact from '../components/RepContact.vue'

defineProps({ territoryId: { type: String, default: '' } })

const emit = defineEmits(['go-cart'])

const products = ref([])
const loading = ref(false)
const errorMsg = ref('')

const selectedCategory = ref('all')
const selectedTemp = ref('all')
const searchText = ref('')
const qtyDrafts = ref({})
const recentlyAddedId = ref('')

const tempFilters = [
  { id: 'all', label: 'All Zones' },
  { id: 'ambient', label: 'Ambient' },
  { id: 'chilled', label: 'Chilled (0–7°C)' },
  { id: 'frozen', label: 'Frozen (-18°C)' }
]

const tempLabelMap = {
  ambient: 'Ambient',
  chilled: 'Chilled (0–7°C)',
  frozen: 'Frozen (-18°C)'
}

function getTempLabel(product) {
  return product.tempLabel || tempLabelMap[product.tempZone] || 'Ambient'
}

const categories = computed(() => {
  const uniqueCats = [...new Set(products.value.map((p) => p.category).filter(Boolean))]
  return [
    { id: 'all', label: 'All Categories' },
    ...uniqueCats.map((cat) => ({ id: cat, label: cat }))
  ]
})

async function loadProducts() {
  loading.value = true
  errorMsg.value = ''
  try {
    products.value = await fetchProducts()
  } catch (err) {
    errorMsg.value = err.message || 'Failed to load products.'
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  loadProducts()
})

const filteredProducts = computed(() => {
  const kw = searchText.value.trim().toLowerCase()
  return products.value.filter((p) => {
    const matchCat = selectedCategory.value === 'all' || p.category === selectedCategory.value
    const matchTemp = selectedTemp.value === 'all' || p.tempZone === selectedTemp.value
    const matchKw =
      !kw ||
      (p.name || '').toLowerCase().includes(kw) ||
      (p.sku || '').toLowerCase().includes(kw) ||
      (p.spec || '').toLowerCase().includes(kw)
    return matchCat && matchTemp && matchKw
  })
})

function getDraftQty(productId) {
  return qtyDrafts.value[productId] ?? 1
}

function stepDraftQty(productId, delta) {
  const next = Math.max(1, (Number(getDraftQty(productId)) || 0) + delta)
  qtyDrafts.value = { ...qtyDrafts.value, [productId]: next }
}

// Keeps an empty field empty while typing; isValidDraft decides whether it can be added
function setDraftQty(productId, raw) {
  qtyDrafts.value = { ...qtyDrafts.value, [productId]: raw === '' ? '' : Number(raw) }
}

function isValidDraft(productId) {
  const qty = getDraftQty(productId)
  return Number.isInteger(qty) && qty >= 1
}

// Cases beyond current stock, including what is already in the cart
function getOverStock(product) {
  if (product.discontinued || !isValidDraft(product.id)) return 0
  return Math.max(0, getInCartQty(product.id) + getDraftQty(product.id) - Math.max(0, product.stock))
}

function canAdd(product) {
  return !product.discontinued && isValidDraft(product.id) && getOverStock(product) <= maxOverStock
}

function getInCartQty(productId) {
  const found = cartItems.value.find((item) => item.id === productId)
  return found ? found.qty : 0
}

function handleAdd(product) {
  if (!canAdd(product)) return
  const qty = getDraftQty(product.id)
  addProductToCart(product, qty)
  recentlyAddedId.value = product.id
  qtyDrafts.value = { ...qtyDrafts.value, [product.id]: 1 }
}

function resetFilters() {
  selectedCategory.value = 'all'
  selectedTemp.value = 'all'
  searchText.value = ''
}
</script>

<template>
  <main class="catalog-container">
    <!-- Left Category & Temperature Filter Sidebar -->
    <aside class="filter-sidebar">
      <div class="filter-card">
        <h2 class="filter-title">Categories</h2>
        <ul class="cat-list">
          <li v-for="cat in categories" :key="cat.id">
            <button
              type="button"
              class="cat-btn"
              :class="{ active: selectedCategory === cat.id }"
              @click="selectedCategory = cat.id"
            >
              {{ cat.label }}
            </button>
          </li>
        </ul>
      </div>

      <div class="filter-card">
        <h2 class="filter-title">Temperature Zone</h2>
        <div class="temp-chip-group">
          <button
            v-for="t in tempFilters"
            :key="t.id"
            type="button"
            class="temp-chip"
            :class="{ active: selectedTemp === t.id }"
            @click="selectedTemp = t.id"
          >
            {{ t.label }}
          </button>
        </div>
        <p class="filter-hint">
          Chilled/frozen items are packed separately from ambient items. Cold-chain freight is recommended.
        </p>
      </div>
    </aside>

    <!-- Right Wholesale Case Product Grid -->
    <section class="catalog-main">
      <div class="toolbar-card">
        <div class="toolbar-top">
          <div>
            <h2 class="catalog-heading">B2B Wholesale Case Catalog</h2>
            <p class="catalog-sub">
              Showing <strong>{{ filteredProducts.length }}</strong> wholesale items · NT$ 800 bulk discount on orders of 10+ cases
            </p>
          </div>
          <button type="button" class="primary-btn" @click="emit('go-cart')">
            Go to Cart ({{ cartItems.length }} {{ cartItems.length === 1 ? 'item' : 'items' }})
          </button>
        </div>

        <div class="search-row">
          <input
            v-model="searchText"
            type="text"
            class="search-input"
            placeholder="Search by product name, SKU, or case spec (e.g., Chai, Chang, SKU-00001)..."
          />
          <button
            v-if="selectedCategory !== 'all' || selectedTemp !== 'all' || searchText"
            type="button"
            class="reset-btn"
            @click="resetFilters"
          >
            Clear Filters
          </button>
        </div>
      </div>

      <div v-if="loading" class="empty-box">
        Loading wholesale catalog from database...
      </div>

      <div v-else-if="errorMsg" class="empty-box">
        Failed to load products: {{ errorMsg }}
      </div>

      <div v-else-if="filteredProducts.length === 0" class="empty-box">
        No wholesale products match your current filters. Try adjusting the category, temperature zone, or search keyword.
      </div>

      <div v-else class="product-grid">
        <article v-for="product in filteredProducts" :key="product.id" class="product-card">
          <div class="card-top-meta">
            <span
              class="badge-temp"
              :class="product.tempZone === 'ambient' ? 'temp-ambient' : 'temp-cold'"
            >
              {{ getTempLabel(product) }}
            </span>
            <span v-if="product.badge" class="badge-tag">{{ product.badge }}</span>
            <span v-if="product.discontinued" class="badge-discontinued">Discontinued</span>
            <span class="sku-label">{{ product.sku }}</span>
          </div>

          <h3 class="product-name">{{ product.name }}</h3>
          <p class="product-spec">{{ product.spec }}</p>

          <div class="price-box">
            <div class="wholesale-price">{{ formatTWD(product.unitPrice) }}</div>
            <div class="per-box">/ case (excl. tax)</div>
          </div>

          <div v-if="product.stock > 0" class="stock-line">
            In stock: {{ product.stock }} {{ product.stock === 1 ? 'case' : 'cases' }}
          </div>
          <div v-else-if="product.incoming > 0 && !product.discontinued" class="stock-line stock-incoming">
            Restocking: {{ product.incoming }} {{ product.incoming === 1 ? 'case' : 'cases' }} available
          </div>
          <div v-else class="stock-line stock-empty">Out of stock</div>

          <div class="in-cart-status">
            <span v-if="getInCartQty(product.id) > 0" class="in-cart-badge">
              In cart: {{ getInCartQty(product.id) }} {{ getInCartQty(product.id) === 1 ? 'case' : 'cases' }}
            </span>
            <span v-else class="no-cart-text">Not in cart</span>
          </div>

          <div v-if="!product.discontinued && !isValidDraft(product.id)" class="qty-notice qty-blocked">
            Enter a whole number of 1 or more.
          </div>
          <div v-else-if="getOverStock(product) > maxOverStock" class="qty-notice qty-blocked">
            You can order up to {{ maxOverStock }} cases beyond our stock
            ({{ Math.max(0, product.stock) + maxOverStock }} in total, including your cart).
            For larger orders, please contact your sales representative:
            <RepContact :territory-id="territoryId" />
          </div>
          <div v-else-if="getOverStock(product) > 0" class="qty-notice">
            Not enough stock: {{ getOverStock(product) }} {{ getOverStock(product) === 1 ? 'case' : 'cases' }}
            will need to be ordered from our supplier.
          </div>

          <div class="card-footer-actions">
            <div class="qty-stepper">
              <button
                type="button"
                class="step-q-btn"
                :disabled="product.discontinued || getDraftQty(product.id) <= 1"
                @click="stepDraftQty(product.id, -1)"
              >
                −
              </button>
              <input
                type="number"
                min="1"
                step="1"
                class="step-q-input"
                :value="getDraftQty(product.id)"
                :disabled="product.discontinued"
                :aria-label="`Cases of ${product.name}`"
                @input="setDraftQty(product.id, $event.target.value)"
                @keyup.enter="handleAdd(product)"
              />
              <button
                type="button"
                class="step-q-btn"
                :disabled="product.discontinued"
                @click="stepDraftQty(product.id, 1)"
              >
                +
              </button>
            </div>

            <button
              type="button"
              class="add-cart-btn"
              :class="{ added: recentlyAddedId === product.id }"
              :disabled="!canAdd(product)"
              @click="handleAdd(product)"
            >
              {{ product.discontinued ? 'Unavailable' : recentlyAddedId === product.id ? '✓ Added to Cart' : 'Add to Cart' }}
            </button>
          </div>
        </article>
      </div>
    </section>
  </main>
</template>

<style scoped>
.catalog-container {
  max-width: 1280px;
  margin: 20px auto 0;
  padding: 0 24px;
  display: grid;
  grid-template-columns: 240px minmax(0, 1fr);
  gap: 20px;
  align-items: start;
}

.filter-sidebar {
  display: flex;
  flex-direction: column;
  gap: 14px;
  position: sticky;
  top: 76px;
}

.filter-card,
.toolbar-card,
.product-card,
.empty-box {
  background: #ffffff;
  border-radius: 10px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
}

.filter-card {
  padding: 16px;
}

.filter-title {
  margin: 0 0 10px;
  font-size: 14px;
  font-weight: 700;
  color: #0f172a;
}

.cat-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.cat-btn {
  width: 100%;
  text-align: left;
  background: transparent;
  border: none;
  padding: 8px 10px;
  border-radius: 6px;
  font-size: 13px;
  font-weight: 500;
  color: #334155;
  cursor: pointer;
}

.cat-btn:hover {
  background: #f1f5f9;
}

.cat-btn.active {
  background: #eef6ff;
  color: #0073e9;
  font-weight: 700;
}

.temp-chip-group {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.temp-chip {
  border: 1px solid #cbd5e1;
  background: #ffffff;
  color: #334155;
  font-size: 12px;
  font-weight: 600;
  padding: 5px 10px;
  border-radius: 999px;
  cursor: pointer;
}

.temp-chip.active {
  border-color: #0073e9;
  background: #0073e9;
  color: #ffffff;
}

.filter-hint {
  margin: 10px 0 0;
  font-size: 11px;
  color: #64748b;
  line-height: 1.5;
}

.catalog-main {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.toolbar-card {
  padding: 18px 20px;
}

.toolbar-top {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 14px;
}

.catalog-heading {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
}

.catalog-sub {
  margin: 4px 0 0;
  font-size: 13px;
  color: #64748b;
}

.search-row {
  display: flex;
  gap: 10px;
}

.search-input {
  flex: 1;
  height: 38px;
  padding: 0 12px;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  font-size: 14px;
}

.search-input:focus {
  outline: none;
  border-color: #0073e9;
}

.reset-btn {
  height: 38px;
  padding: 0 12px;
  border: 1px solid #cbd5e1;
  background: #f8fafc;
  color: #334155;
  border-radius: 6px;
  font-size: 13px;
  cursor: pointer;
  white-space: nowrap;
}

.product-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.product-card {
  padding: 18px;
  display: flex;
  flex-direction: column;
  border: 1px solid #e2e8f0;
}

.card-top-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 10px;
}

.badge-temp {
  font-size: 11px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 4px;
}

.temp-ambient {
  background: #f1f5f9;
  color: #334155;
}

.temp-cold {
  background: #e0f2fe;
  color: #0369a1;
}

.badge-discontinued {
  font-size: 11px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 4px;
  background: #e2e8f0;
  color: #475569;
}

.stock-line {
  margin-bottom: 8px;
  font-size: 13px;
  font-weight: 600;
  color: #15803d;
}

.stock-line.stock-incoming {
  color: #b45309;
}

.stock-line.stock-empty {
  color: #b91c1c;
}

.add-cart-btn:disabled {
  background: #cbd5e1;
  color: #475569;
  cursor: not-allowed;
}

.badge-tag {
  background: #0f3d7a;
  color: #ffffff;
  font-size: 11px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 4px;
}

.sku-label {
  font-size: 12px;
  color: #64748b;
  margin-left: auto;
}

.product-name {
  margin: 0 0 6px;
  font-size: 15px;
  font-weight: 700;
  line-height: 1.4;
}

.product-spec {
  margin: 0 0 12px;
  font-size: 12px;
  color: #64748b;
  line-height: 1.45;
}

.price-box {
  display: flex;
  align-items: baseline;
  gap: 6px;
  margin-bottom: 8px;
}

.wholesale-price {
  font-size: 19px;
  font-weight: 800;
  color: #e31837;
}

.per-box {
  font-size: 12px;
  color: #64748b;
}

.in-cart-status {
  margin-bottom: 12px;
  min-height: 20px;
  font-size: 12px;
}

.in-cart-badge {
  color: #15803d;
  font-weight: 700;
}

.no-cart-text {
  color: #94a3b8;
}

.card-footer-actions {
  margin-top: auto;
  display: flex;
  align-items: center;
  gap: 10px;
}

.qty-stepper {
  display: flex;
  align-items: center;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  overflow: hidden;
}

.step-q-btn {
  width: 28px;
  height: 34px;
  border: none;
  background: #f8fafc;
  font-size: 15px;
  font-weight: 700;
  cursor: pointer;
}

.step-q-btn:disabled {
  opacity: 0.35;
  cursor: not-allowed;
}

.step-q-input {
  width: 58px;
  height: 34px;
  border: none;
  text-align: center;
  font-size: 13px;
  font-weight: 600;
  appearance: textfield;
}

.step-q-input::-webkit-inner-spin-button,
.step-q-input::-webkit-outer-spin-button {
  appearance: none;
  margin: 0;
}

.qty-notice {
  margin-bottom: 10px;
  font-size: 12px;
  font-weight: 600;
  line-height: 1.5;
  color: #b45309;
}

.qty-notice.qty-blocked {
  color: #b91c1c;
}

.add-cart-btn {
  flex: 1;
  height: 36px;
  background: #0073e9;
  color: #ffffff;
  border: none;
  border-radius: 6px;
  font-size: 13px;
  font-weight: 700;
  cursor: pointer;
}

.add-cart-btn:hover:not(:disabled) {
  background: #005bb8;
}

.add-cart-btn.added {
  background: #15803d;
}

.primary-btn {
  background: #0f3d7a;
  color: #ffffff;
  border: none;
  border-radius: 8px;
  padding: 10px 16px;
  font-size: 13px;
  font-weight: 700;
  cursor: pointer;
}

.primary-btn:hover {
  background: #092954;
}

.empty-box {
  padding: 36px;
  text-align: center;
  color: #64748b;
  font-size: 14px;
}

@media (max-width: 960px) {
  .catalog-container {
    grid-template-columns: 1fr;
  }

  .filter-sidebar {
    position: static;
  }
}

@media (max-width: 680px) {
  .product-grid {
    grid-template-columns: 1fr;
  }
}
</style>