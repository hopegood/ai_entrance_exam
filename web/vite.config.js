import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue()],
  // 关键：配置代理
  server: {
    proxy: {
      // 把 /api 开头的请求，转发到后端 8000 端口
      '/api': {
        target: 'http://localhost:8000', // 你的后端真实地址
        changeOrigin: true, // 允许跨域
      }
    }
  }
})
