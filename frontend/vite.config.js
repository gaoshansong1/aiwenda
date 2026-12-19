import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    // 开发代理：前端请求 /api/xxx 时，自动转发给后端 8000 端口
    // 好处：代码里只写 '/api/...'，不用到处写死 http://127.0.0.1:8000
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})
