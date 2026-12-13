import { fileURLToPath, URL } from 'node:url'

import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import vueDevTools from 'vite-plugin-vue-devtools'

// https://vite.dev/config/
export default defineConfig({
  plugins: [
    vue(),
    vueDevTools(),
  ],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  build: {
    rollupOptions: {
      // 多頁面：index.html 為顧客端，employee.html 為員工端
      input: {
        main: fileURLToPath(new URL('./index.html', import.meta.url)),
        employee: fileURLToPath(new URL('./employee.html', import.meta.url)),
      },
    },
  },
  server: {
    // 允許透過 ngrok 等反向代理或外部網域存取開發伺服器
    allowedHosts: true,
    proxy: {
      // 員工端 API（較具體的前綴須放在前面）轉給本機 FastAPI（06_backend）
      '/api/employee': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      // 顧客端 B2B API 轉給本機 Express（04_backend）
      '/api': {
        target: 'http://127.0.0.1:3001',
        changeOrigin: true,
      },
    },
  },
})
