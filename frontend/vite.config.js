// Vite 构建与开发服务器配置
import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

export default defineConfig({
  // 启用 Vue 3 单文件组件（.vue）支持插件
  plugins: [vue()],
  // 本地开发服务器配置
  server: {
    // 前端运行端口
    port: 5173,
    // 接口代理：将前端发往 /api 的请求自动转发到后端 8000 端口，避免写死域名并解决跨域
    proxy: {
      '/api': {
        // 后端 FastAPI 服务地址
        target: 'http://127.0.0.1:8000',
        // 修改请求头中的 Origin，使后端认为请求来自目标源
        changeOrigin: true,
      },
    },
  },
})
