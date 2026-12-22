<template>
  <!-- 整体左右分栏布局：App.vue 只负责总控布局和协调 3 个独立子组件之间的数据流 -->
  <div class="layout">
    <!-- 左侧边栏：文档库 + 历史会话 -->
    <aside class="sidebar">
      <div class="brand">📚 AI 文档助手</div>

      <!-- 子组件 1：文档库（双向绑定选中文档 ID，并同步完整文档列表） -->
      <div class="panel">
        <DocumentPanel
          v-model:selectedIds="selectedDocIds"
          @docs-loaded="allDocs = $event"
        />
      </div>

      <!-- 子组件 2：历史会话列表（双向绑定当前会话 ID，并通知当前会话对象） -->
      <div class="panel">
        <SessionList
          ref="sessionListRef"
          v-model:currentSessionId="currentSessionId"
          @select="currentSession = $event"
        />
      </div>
    </aside>

    <!-- 子组件 3：右侧流式聊天区 -->
    <ChatBox
      :session-id="currentSessionId"
      :session-title="currentSession?.title || ''"
      :selected-docs="selectedDocs"
      :health="health"
      @session-created="handleSessionCreated"
      @messages-updated="refreshSessions"
    />
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import axios from 'axios'
import DocumentPanel from './components/DocumentPanel.vue'
import SessionList from './components/SessionList.vue'
import ChatBox from './components/ChatBox.vue'

// 后端与大模型健康状态
const health = ref(null)

// 全部已上传文档列表（由 DocumentPanel 同步上来）
const allDocs = ref([])

// 当前勾选的参考文档 ID 列表
const selectedDocIds = ref([])

// 根据已选 ID 计算出完整的参考文档对象列表，传给 ChatBox 展示文件名和发请求
const selectedDocs = computed(() =>
  allDocs.value.filter((d) => selectedDocIds.value.includes(d.id))
)

// 左侧 SessionList 子组件引用
const sessionListRef = ref(null)

// 当前选中的会话 ID 与会话对象
const currentSessionId = ref(null)
const currentSession = ref(null)

// 检查后端与 API Key 配置状态
async function loadHealth() {
  try {
    const res = await axios.get('/api/health')
    health.value = res.data
  } catch {
    health.value = false
  }
}

// 当 ChatBox 自动帮用户新建会话时，同步更新父组件状态并刷新左侧列表
function handleSessionCreated(session) {
  currentSessionId.value = session.id
  currentSession.value = session
  sessionListRef.value?.loadSessions()
}

// 聊天结束后刷新左侧会话列表（同步自动生成的新标题与消息条数）
function refreshSessions() {
  sessionListRef.value?.loadSessions()
}

// 页面首次挂载完成后检查一次后端连接状态
onMounted(loadHealth)
</script>

<style scoped>
/* 整体页面铺满视口高度，采用左右弹性布局 */
.layout {
  display: flex;
  height: 100vh;
}

/* 左侧边栏固定宽度，内部上下排列 */
.sidebar {
  width: 300px;
  background: #ffffff;
  border-right: 1px solid #e5e7eb;
  display: flex;
  flex-direction: column;
  padding: 16px;
  gap: 14px;
}

/* 左上角应用标题 */
.brand {
  font-size: 18px;
  font-weight: 700;
}

/* 左侧上下两个卡片面板（各占一半高度，支持内部滚动） */
.panel {
  flex: 1;
  min-height: 0;
  border: 1px solid #e5e7eb;
  border-radius: 10px;
  padding: 12px;
  display: flex;
  flex-direction: column;
}
</style>
