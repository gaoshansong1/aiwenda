<template>
  <div class="layout">
    <!-- 左侧边栏 -->
    <aside class="sidebar">
      <div class="brand">📚 AI 文档助手</div>

      <!-- 第 2 关：独立的文档库子组件，用 v-model:selectedIds 双向同步选中的文档 -->
      <div class="panel">
        <DocumentPanel v-model:selectedIds="selectedDocIds" />
      </div>

      <!-- 第 3 关再替换成独立会话组件 -->
      <div class="panel">
        <div class="panel-title">历史会话</div>
        <el-empty description="第 3 关：会话列表" :image-size="52" />
      </div>
    </aside>

    <!-- 右侧聊天区 -->
    <main class="chat">
      <div class="chat-header">
        <div class="header-left">
          <span>新对话</span>
          <el-tag size="small" type="info">已选 {{ selectedDocIds.length }} 篇参考文档</el-tag>
        </div>
        <el-tag v-if="health === null" type="info">正在连接后端…</el-tag>
        <el-tag v-else-if="!health" type="danger">后端未启动</el-tag>
        <el-tag v-else-if="!health.ai_configured" type="warning">后端已连接，未配置 API Key</el-tag>
        <el-tag v-else type="success">AI 已就绪：{{ health.model }}</el-tag>
      </div>

      <div class="chat-body">
        <el-result
          icon="success"
          title="第 2 关：文档上传与解析已就绪"
          sub-title="在左侧上传 .txt / .md / .pdf，点文件名可以预览解析出的全文，勾选文档会同步到右上角"
        >
          <template #extra>
            <el-button type="primary" :loading="pinging" @click="pingAI">测试 AI 连通</el-button>
          </template>
        </el-result>

        <el-alert v-if="pingReply" :title="pingReply" type="success" :closable="false" show-icon />
        <el-alert v-if="pingError" :title="pingError" type="error" :closable="false" show-icon />
      </div>
    </main>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import axios from 'axios'
import DocumentPanel from './components/DocumentPanel.vue'

const health = ref(null)
const pinging = ref(false)
const pingReply = ref('')
const pingError = ref('')

// 父组件保存“当前勾选了哪些文档”，传给左侧 DocumentPanel，第 4 关也会传给右侧聊天区
const selectedDocIds = ref([])

async function loadHealth() {
  try {
    const res = await axios.get('/api/health')
    health.value = res.data
  } catch {
    health.value = false
  }
}

async function pingAI() {
  pinging.value = true
  pingReply.value = ''
  pingError.value = ''
  try {
    const res = await axios.get('/api/ai/ping')
    pingReply.value = `AI 回复：${res.data.reply}`
  } catch (err) {
    pingError.value = err.response?.data?.detail || '请求失败，请检查后端是否启动'
  } finally {
    pinging.value = false
  }
}

onMounted(loadHealth)
</script>

<style scoped>
.layout {
  display: flex;
  height: 100vh;
}

.sidebar {
  width: 300px;
  background: #ffffff;
  border-right: 1px solid #e5e7eb;
  display: flex;
  flex-direction: column;
  padding: 16px;
  gap: 14px;
}

.brand {
  font-size: 18px;
  font-weight: 700;
}

.panel {
  flex: 1;
  min-height: 0;
  border: 1px solid #e5e7eb;
  border-radius: 10px;
  padding: 12px;
  display: flex;
  flex-direction: column;
}

.panel-title {
  font-size: 13px;
  font-weight: 600;
  color: #374151;
  margin-bottom: 8px;
}

.chat {
  flex: 1;
  display: flex;
  flex-direction: column;
}

.chat-header {
  height: 56px;
  padding: 0 20px;
  background: #ffffff;
  border-bottom: 1px solid #e5e7eb;
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-weight: 600;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 10px;
}

.chat-body {
  flex: 1;
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  max-width: 760px;
  width: 100%;
  margin: 0 auto;
}
</style>
