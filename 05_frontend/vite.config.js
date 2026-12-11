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
    proxy: {
      // 開發時將 API 請求轉給本機 FastAPI（06_backend）
      '/api': 'http://127.0.0.1:8000',
    },
  },
})
