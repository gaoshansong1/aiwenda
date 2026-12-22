<template>
  <!-- 历史会话子组件根容器 -->
  <div class="session-panel">
    <!-- 面板顶部：标题与新建对话按钮 -->
    <div class="panel-header">
      <span class="panel-title">历史会话（{{ sessions.length }}）</span>
      <el-button type="primary" size="small" :loading="creating" @click="createSession">
        + 新建对话
      </el-button>
    </div>

    <!-- 会话滚动列表 -->
    <div class="session-list">
      <!-- 没有任何会话时显示空状态 -->
      <el-empty v-if="sessions.length === 0" description="点击右上角新建对话" :image-size="52" />

      <!-- 循环渲染每一条会话，当前选中的会话自动高亮 active 样式 -->
      <div
        v-for="s in sessions"
        :key="s.id"
        class="session-item"
        :class="{ active: s.id === currentSessionId }"
        @click="selectSession(s)"
      >
        <!-- 会话标题与消息数量 -->
        <div class="session-info">
          <div class="session-title">{{ s.title }}</div>
          <div class="session-meta">{{ s.message_count }} 条消息 · {{ s.created_at.slice(5, 16) }}</div>
        </div>

        <!-- 重命名与删除按钮（.stop 阻止点击事件冒泡触发整行选中） -->
        <div class="session-actions" @click.stop>
          <el-button link type="primary" size="small" @click="renameSession(s)">改</el-button>
          <el-button link type="danger" size="small" @click="removeSession(s)">删</el-button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import axios from 'axios'
import { ElMessage, ElMessageBox } from 'element-plus'

// 声明接收父组件传入的当前选中会话 ID
const props = defineProps({
  currentSessionId: {
    type: Number,
    default: null,
  },
})

// 声明向父组件发送的事件：更新当前选中 ID、同步当前会话标题
const emit = defineEmits(['update:currentSessionId', 'select'])

// 从后端拉取到的全部会话列表
const sessions = ref([])

// 是否正在新建会话（控制按钮加载转圈状态）
const creating = ref(false)

// 向后端 GET /api/sessions 拉取会话列表
async function loadSessions() {
  const res = await axios.get('/api/sessions')
  sessions.value = res.data

  // 如果当前没有选中会话且列表非空，默认自动选中最新的一条
  if (!props.currentSessionId && sessions.value.length > 0) {
    selectSession(sessions.value[0])
    return
  }

  // 如果当前已有选中会话，顺便同步它的最新标题给父组件
  const current = sessions.value.find((s) => s.id === props.currentSessionId)
  if (current) {
    emit('select', current)
  }
}

// 切换选中某个会话，并把完整会话信息通知父组件
function selectSession(session) {
  emit('update:currentSessionId', session.id)
  emit('select', session)
}

// 点击“+ 新建对话”：调用后端 POST /api/sessions 并立刻切到新会话
async function createSession() {
  creating.value = true
  try {
    const res = await axios.post('/api/sessions', { title: '新对话' })
    await loadSessions()
    selectSession(res.data)
    ElMessage.success('已新建对话')
  } finally {
    creating.value = false
  }
}

// 弹出输入框重命名指定会话
async function renameSession(session) {
  let newTitle = ''
  try {
    const result = await ElMessageBox.prompt('请输入新的对话标题', '重命名会话', {
      inputValue: session.title,
      confirmButtonText: '保存',
      cancelButtonText: '取消',
    })
    newTitle = result.value?.trim()
  } catch {
    // 用户点击取消
    return
  }

  if (!newTitle) {
    ElMessage.warning('标题不能为空')
    return
  }

  await axios.patch(`/api/sessions/${session.id}`, { title: newTitle })
  ElMessage.success('已重命名')
  await loadSessions()
}

// 二次确认后删除指定会话（后端会级联删除该会话下的全部聊天记录）
async function removeSession(session) {
  try {
    await ElMessageBox.confirm(
      `确定删除会话「${session.title}」及其全部聊天记录吗？`,
      '删除会话',
      {
        type: 'warning',
        confirmButtonText: '删除',
        cancelButtonText: '取消',
      }
    )
  } catch {
    return
  }

  await axios.delete(`/api/sessions/${session.id}`)
  ElMessage.success('会话已删除')

  // 如果删掉的正好是当前选中的会话，先清空选中态
  const wasCurrent = props.currentSessionId === session.id
  if (wasCurrent) {
    emit('update:currentSessionId', null)
    emit('select', null)
  }

  // 重新拉取列表（如果还有其他会话，会在 loadSessions 里自动选中最新一条）
  await loadSessions()
}

// 向父组件暴露 loadSessions 方法（方便第 4 关发送新消息后刷新左侧消息条数和标题）
defineExpose({ loadSessions })

// 组件首次挂载完成后自动加载会话列表
onMounted(loadSessions)
</script>

<style scoped>
/* 面板垂直弹性布局，确保内部会话列表能独立滚动 */
.session-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}

/* 顶部标题与新建按钮左右对齐 */
.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}

/* 面板标题文字样式 */
.panel-title {
  font-size: 13px;
  font-weight: 600;
  color: #374151;
}

/* 会话滚动列表容器 */
.session-list {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

/* 单条会话行样式 */
.session-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 10px;
  border-radius: 8px;
  background: #f9fafb;
  cursor: pointer;
  border: 1px solid transparent;
}

/* 鼠标悬停会话行的高亮效果 */
.session-item:hover {
  background: #eff6ff;
}

/* 当前选中会话的激活边框与背景色 */
.session-item.active {
  background: #eff6ff;
  border-color: #93c5fd;
}

/* 会话标题与副信息容器 */
.session-info {
  flex: 1;
  min-width: 0;
}

/* 会话标题单行截断 */
.session-title {
  font-size: 13px;
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* 消息数与时间小字 */
.session-meta {
  font-size: 11px;
  color: #6b7280;
  margin-top: 2px;
}

/* 右侧操作按钮组不换行 */
.session-actions {
  display: flex;
  gap: 4px;
  flex-shrink: 0;
}
</style>
