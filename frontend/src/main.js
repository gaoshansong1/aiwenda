// 前端应用启动入口文件
import { createApp } from 'vue'
import ElementPlus from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import 'element-plus/dist/index.css'
import './style.css'
import App from './App.vue'

// 创建 Vue 应用实例，全局注册 Element Plus 组件库（启用中文语言包），并挂载到 index.html 的 #app 节点
createApp(App).use(ElementPlus, { locale: zhCn }).mount('#app')
