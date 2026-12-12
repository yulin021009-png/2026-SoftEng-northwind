import { createRouter, createWebHashHistory } from 'vue-router'

import { isLoggedIn, session } from './session'
import LoginView from './views/LoginView.vue'
import ChangePasswordView from './views/ChangePasswordView.vue'
import DashboardView from './views/DashboardView.vue'
import OrderDetailView from './views/OrderDetailView.vue'
import RestockListView from './views/RestockListView.vue'
import StockView from './views/StockView.vue'

// 使用 hash 路由（employee.html#/orders/10248），部署時不需額外設定伺服器 fallback
const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/login', name: 'login', component: LoginView, meta: { public: true, title: '員工登入' } },
    { path: '/change-password', name: 'change-password', component: ChangePasswordView, meta: { title: '變更密碼' } },
    { path: '/', name: 'dashboard', component: DashboardView, meta: { title: '我的轄區與訂單' } },
    { path: '/orders/:id(\\d+)', name: 'order', component: OrderDetailView, props: true, meta: { title: '訂單明細' } },
    { path: '/restock', name: 'restock', component: RestockListView, meta: { title: '補貨通知紀錄' } },
    { path: '/stock', name: 'stock', component: StockView, meta: { title: '庫存與叫貨' } },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

router.beforeEach((to) => {
  const loggedIn = isLoggedIn()
  if (to.meta.public) {
    return loggedIn ? { name: 'dashboard' } : true
  }
  if (!loggedIn) {
    return { name: 'login', query: to.fullPath !== '/' ? { redirect: to.fullPath } : {} }
  }
  if (session.mustChangePassword && to.name !== 'change-password') {
    return { name: 'change-password' }
  }
  return true
})

router.afterEach((to) => {
  document.title = `${to.meta.title ? `${to.meta.title}｜` : ''}Northwind 員工後台`
})

export default router
