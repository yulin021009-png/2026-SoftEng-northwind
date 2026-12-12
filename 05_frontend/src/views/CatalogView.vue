<script setup>
import { ref, computed } from 'vue'
import {
  categories,
  catalogProducts,
  cartItems,
  addProductToCart,
  formatTWD
} from '../data/mockData'

const emit = defineEmits(['go-cart'])

const selectedCategory = ref('all')
const selectedTemp = ref('all')
const searchText = ref('')
const qtyDrafts = ref({})
const recentlyAddedId = ref('')

const tempFilters = [
  { id: 'all', label: '全部溫層' },
  { id: 'ambient', label: '常溫' },
  { id: 'chilled', label: '冷藏 0–7°C' },
  { id: 'frozen', label: '冷凍 -18°C' }
]

const filteredProducts = computed(() => {
  const kw = searchText.value.trim().toLowerCase()
  return catalogProducts.filter((p) => {
    const matchCat = selectedCategory.value === 'all' || p.category === selectedCategory.value
    const matchTemp = selectedTemp.value === 'all' || p.tempZone === selectedTemp.value
    const matchKw =
      !kw ||
      p.name.toLowerCase().includes(kw) ||
      p.sku.toLowerCase().includes(kw) ||
      p.spec.toLowerCase().includes(kw)
    return matchCat && matchTemp && matchKw
  })
})

function getDraftQty(productId) {
  return qtyDrafts.value[productId] ?? 1
}

function stepDraftQty(productId, delta) {
  const next = Math.max(1, getDraftQty(productId) + delta)
  qtyDrafts.value = { ...qtyDrafts.value, [productId]: next }
}

function getInCartQty(productId) {
  const found = cartItems.value.find((item) => item.id === productId)
  return found ? found.qty : 0
}

function handleAdd(product) {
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
    <!-- 左側分類與溫層篩選欄 -->
    <aside class="filter-sidebar">
      <div class="filter-card">
        <h2 class="filter-title">商品分類</h2>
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
        <h2 class="filter-title">配送溫層</h2>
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
          冷藏／冷凍品項不與常溫混箱，建議搭配低溫冷鏈貨運。
        </p>
      </div>
    </aside>

    <!-- 右側整箱批發商品列表 -->
    <section class="catalog-main">
      <div class="toolbar-card">
        <div class="toolbar-top">
          <div>
            <h2 class="catalog-heading">企業整箱批發目錄</h2>
            <p class="catalog-sub">
              共顯示 <strong>{{ filteredProducts.length }}</strong> 項整箱商品 · 單筆滿 10 箱享量販折抵 NT$ 800
            </p>
          </div>
          <button type="button" class="primary-btn" @click="emit('go-cart')">
            前往採購購物車（{{ cartItems.length }} 項）
          </button>
        </div>

        <div class="search-row">
          <input
            v-model="searchText"
            type="text"
            class="search-input"
            placeholder="搜尋品名、SKU 編號或整箱規格（例如：咖啡豆、鮮奶油、SKU-51903）..."
          />
          <button
            v-if="selectedCategory !== 'all' || selectedTemp !== 'all' || searchText"
            type="button"
            class="reset-btn"
            @click="resetFilters"
          >
            清除篩選
          </button>
        </div>
      </div>

      <div v-if="filteredProducts.length === 0" class="empty-box">
        找不到符合條件的批發商品，請調整分類、溫層或關鍵字。
      </div>

      <div v-else class="product-grid">
        <article v-for="product in filteredProducts" :key="product.id" class="product-card">
          <div class="card-top-meta">
            <span
              class="badge-temp"
              :class="product.tempZone === 'ambient' ? 'temp-ambient' : 'temp-cold'"
            >
              {{ product.tempLabel }}
            </span>
            <span class="badge-tag">{{ product.badge }}</span>
            <span class="sku-label">{{ product.sku }}</span>
          </div>

          <h3 class="product-name">{{ product.name }}</h3>
          <p class="product-spec">{{ product.spec }}</p>

          <div class="price-box">
            <div class="wholesale-price">{{ formatTWD(product.unitPrice) }}</div>
            <div class="per-box">/ 箱（未稅批發價）</div>
          </div>

          <div class="in-cart-status">
            <span v-if="getInCartQty(product.id) > 0" class="in-cart-badge">
              購物車已加入 {{ getInCartQty(product.id) }} 箱
            </span>
            <span v-else class="no-cart-text">尚未加入購物車</span>
          </div>

          <div class="card-footer-actions">
            <div class="qty-stepper">
              <button
                type="button"
                class="step-q-btn"
                :disabled="getDraftQty(product.id) <= 1"
                @click="stepDraftQty(product.id, -1)"
              >
                −
              </button>
              <span class="step-q-val">{{ getDraftQty(product.id) }} 箱</span>
              <button type="button" class="step-q-btn" @click="stepDraftQty(product.id, 1)">
                ＋
              </button>
            </div>

            <button
              type="button"
              class="add-cart-btn"
              :class="{ added: recentlyAddedId === product.id }"
              @click="handleAdd(product)"
            >
              {{ recentlyAddedId === product.id ? '✓ 已加入購物車' : '加入採購車' }}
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

.step-q-val {
  min-width: 46px;
  text-align: center;
  font-size: 13px;
  font-weight: 600;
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

.add-cart-btn:hover {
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