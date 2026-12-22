<template>
  <!-- 右侧主聊天子组件根容器 -->
  <main class="chat">
    <!-- 顶部状态栏：左侧显示当前会话标题与已勾选的参考文档名，右侧显示 AI 就绪状态 -->
    <div class="chat-header">
      <div class="header-left">
        <span class="header-title">{{ sessionTitle || '新对话' }}</span>
        <!-- 逐个显示当前勾选的参考文档标签 -->
        <div class="ref-tags">
          <el-tag v-if="selectedDocs.length === 0" size="small" type="info">
            普通对话（未选参考文档）
          </el-tag>
          <el-tag
            v-for="doc in selectedDocs"
            :key="doc.id"
            size="small"
            type="primary"
          >
            📄 {{ doc.filename }}
          </el-tag>
        </div>
      </div>

      <!-- 后端与大模型连接状态指示灯 -->
      <div class="header-right">
        <el-tag v-if="health === null" type="info">正在连接后端…</el-tag>
        <el-tag v-else-if="!health" type="danger">后端未启动</el-tag>
        <el-tag v-else-if="!health.ai_configured" type="warning">未配置 API Key</el-tag>
        <el-tag v-else type="success">AI 就绪 · {{ health.model }}</el-tag>
      </div>
    </div>

    <!-- 聊天消息滚动区域 -->
    <div ref="chatBodyRef" class="chat-body">
      <div v-if="loadingMessages" class="loading-tip">正在加载历史消息…</div>

      <!-- 空对话欢迎面板 + 可一键点击的快捷提问胶囊 -->
      <div v-else-if="messages.length === 0" class="welcome-box">
        <div class="welcome-icon">🤖</div>
        <h2>有什么可以帮你？</h2>
        <p class="welcome-sub">
          在左侧上传并勾选文档后，我会优先结合文档内容回答你的问题；也可以直接像普通聊天一样提问。
        </p>
        <div class="quick-list">
          <button
            v-for="prompt in quickPrompts"
            :key="prompt"
            class="quick-btn"
            @click="askQuick(prompt)"
          >
            {{ prompt }}
          </button>
        </div>
      </div>

      <!-- 历史消息与实时流式对话列表 -->
      <div v-else class="message-list">
        <div
          v-for="(msg, idx) in messages"
          :key="msg.id || idx"
          class="msg-row"
          :class="msg.role"
        >
          <div class="msg-bubble">
            <div class="msg-role">{{ msg.role === 'user' ? '你' : 'AI 助手' }}</div>

            <!-- 用户消息使用纯文本保留换行 -->
            <div v-if="msg.role === 'user'" class="msg-text">{{ msg.content }}</div>

            <!-- AI 消息使用 marked 渲染成 Markdown 富文本 -->
            <template v-else>
              <div v-if="!msg.content" class="thinking">正在思考中…</div>
              <div v-else class="markdown-body" v-html="renderMarkdown(msg.content)"></div>

              <!-- AI 回复底部工具栏：生成完成后提供一键复制按钮 -->
              <div
                v-if="msg.content && !(streaming && idx === messages.length - 1)"
                class="msg-actions"
              >
                <el-button link size="small" @click="copyText(msg.content)">复制回答</el-button>
              </div>
            </template>
          </div>
        </div>
      </div>
    </div>

    <!-- 底部提问输入框与发送/停止按钮 -->
    <div class="chat-footer">
      <div class="input-wrap">
        <!-- Enter 直接发送，Shift + Enter 换行 -->
        <el-input
          v-model="question"
          type="textarea"
          :rows="2"
          resize="none"
          :disabled="streaming"
          placeholder="输入你的问题（Enter 发送，Shift + Enter 换行）…"
          @keydown.enter.exact.prevent="sendQuestion"
        />

        <!-- 流式生成中显示红色“停止”按钮，平时显示蓝色“发送”按钮 -->
        <el-button v-if="streaming" type="danger" @click="stopStreaming">
          停止
        </el-button>
        <el-button
          v-else
          type="primary"
          :disabled="!question.trim()"
          @click="sendQuestion"
        >
          发送
        </el-button>
      </div>
    </div>
  </main>
</template>

<script setup>
import { ref, watch, nextTick, onUnmounted } from 'vue'
import axios from 'axios'
import { ElMessage } from 'element-plus'
import { Marked } from 'marked'

// 声明接收父组件传入的当前会话、选中文档和健康状态
const props = defineProps({
  sessionId: {
    type: Number,
    default: null,
  },
  sessionTitle: {
    type: String,
    default: '',
  },
  selectedDocs: {
    type: Array,
    default: () => [],
  },
  health: {
    type: [Object, Boolean],
    default: null,
  },
})

// 声明向父组件发送的事件：自动创建新会话、消息发送完成通知刷新左侧会话栏
const emit = defineEmits(['session-created', 'messages-updated'])

// 配置 Marked 解析器：支持换行和表格，并将原始 HTML 标签转义以防 XSS 注入
const md = new Marked({
  breaks: true,
  gfm: true,
  renderer: {
    html({ text }) {
      return text.replace(/</g, '&lt;').replace(/>/g, '&gt;')
    },
  },
})

// 空对话时展示的快捷示例提问
const quickPrompts = [
  '请帮我总结已勾选文档的核心内容',
  '提取文档中的关键数据、时间节点或结论',
  '用通俗易懂的话解释文档里的专业概念',
]

// 聊天区滚动容器 DOM 引用
const chatBodyRef = ref(null)

// 当前会话的消息列表
const messages = ref([])

// 是否正在加载历史消息
const loadingMessages = ref(false)

// 底部输入框内容
const question = ref('')

// 是否正在接收流式回答
const streaming = ref(false)

// 用于中断正在进行的 fetch 流式请求的控制器
let abortController = null

// 标记自动建新会话后跳过一次 watch 重复加载，避免冲掉本地刚插入的提问气泡
let skipNextWatchLoad = false

// 将 Markdown 文本转换为安全的 HTML 字符串
function renderMarkdown(text) {
  return md.parse(text || '')
}

// 平滑滚动聊天列表到底部
async function scrollToBottom() {
  await nextTick()
  if (chatBodyRef.value) {
    chatBodyRef.value.scrollTop = chatBodyRef.value.scrollHeight
  }
}

// 根据会话 ID 向后端拉取历史消息
async function loadMessages(sid) {
  if (!sid) {
    messages.value = []
    return
  }
  loadingMessages.value = true
  try {
    const res = await axios.get(`/api/sessions/${sid}/messages`)
    messages.value = res.data
    await scrollToBottom()
  } finally {
    loadingMessages.value = false
  }
}

// 点击快捷提问胶囊时，直接填入并发送
function askQuick(prompt) {
  question.value = prompt
  sendQuestion()
}

// 中断正在进行的流式生成
function stopStreaming() {
  if (abortController) {
    abortController.abort()
    abortController = null
  }
}

// 一键复制 AI 回答原文到剪贴板
async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success('已复制到剪贴板')
  } catch {
    ElMessage.error('复制失败，请手动选中复制')
  }
}

// 发送提问并流式读取后端 SSE 回答
async function sendQuestion() {
  const text = question.value.trim()
  if (!text || streaming.value) return

  // 若当前未选中会话，自动帮用户新建一个并通知父组件同步状态
  let sid = props.sessionId
  if (!sid) {
    const res = await axios.post('/api/sessions', { title: '新对话' })
    sid = res.data.id
    skipNextWatchLoad = true
    emit('session-created', res.data)
  }

  // 清空输入框，并在界面上立即插入用户气泡和空的 AI 占位气泡
  question.value = ''
  messages.value.push({ role: 'user', content: text })
  const aiMsg = ref({ role: 'assistant', content: '' })
  messages.value.push(aiMsg.value)
  await scrollToBottom()

  streaming.value = true
  // 创建本次请求专属的中断控制器
  abortController = new AbortController()

  try {
    // 收集当前勾选文档的 ID 列表
    const docIds = props.selectedDocs.map((d) => d.id)

    // 使用原生 fetch 发起 POST 流式请求，并绑定 signal 以支持随时点击“停止”
    const response = await fetch(`/api/sessions/${sid}/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: abortController.signal,
      body: JSON.stringify({
        question: text,
        doc_ids: docIds,
      }),
    })

    if (!response.ok) {
      const errData = await response.json().catch(() => ({}))
      throw new Error(errData.detail || `请求失败（${response.status}）`)
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder('utf-8')
    let buffer = ''

    // 逐块读取后端推送的 SSE 事件并实时拼接到 AI 气泡
    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const events = buffer.split('\n\n')
      buffer = events.pop() || ''

      for (const evt of events) {
        const line = evt.trim()
        if (!line.startsWith('data:')) continue
        const payload = JSON.parse(line.slice(5).trim())

        if (payload.type === 'chunk') {
          aiMsg.value.content += payload.content
          await scrollToBottom()
        } else if (payload.type === 'error') {
          ElMessage.error(payload.message)
          if (!aiMsg.value.content) {
            aiMsg.value.content = payload.message
          }
        }
      }
    }
  } catch (err) {
    // 用户主动点击“停止”触发的 AbortError 视为正常中断，不弹红字错误
    if (err.name === 'AbortError') {
      if (!aiMsg.value.content) {
        aiMsg.value.content = '（已停止生成）'
      }
      ElMessage.info('已停止生成')
    } else {
      ElMessage.error(err.message || '发送失败')
      if (!aiMsg.value.content) {
        aiMsg.value.content = `请求出错：${err.message}`
      }
    }
  } finally {
    streaming.value = false
    abortController = null
    // 通知父组件刷新左侧会话列表（更新自动命名和消息数）
    emit('messages-updated')
  }
}

// 监听父组件传入的 sessionId 变化：切换会话前先停掉旧流，再拉取新会话的历史消息
watch(
  () => props.sessionId,
  (newId) => {
    if (skipNextWatchLoad) {
      skipNextWatchLoad = false
      return
    }
    stopStreaming()
    loadMessages(newId)
  },
  { immediate: true }
)

// 组件卸载时确保清理未完成的流式请求
onUnmounted(stopStreaming)
</script>

<style scoped>
/* 右侧主聊天区域占满剩余宽度，内部上中下纵向布局 */
.chat {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
}

/* 顶部栏 */
.chat-header {
  min-height: 56px;
  padding: 10px 20px;
  background: #ffffff;
  border-bottom: 1px solid #e5e7eb;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

/* 顶部左侧标题与参考文档标签区 */
.header-left {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  min-width: 0;
}

/* 当前会话标题文字 */
.header-title {
  font-weight: 600;
  font-size: 15px;
}

/* 参考文档标签列表 */
.ref-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

/* 顶部右侧状态标签不压缩换行 */
.header-right {
  flex-shrink: 0;
}

/* 中间消息滚动区 */
.chat-body {
  flex: 1;
  overflow-y: auto;
  padding: 24px;
  display: flex;
  flex-direction: column;
  max-width: 880px;
  width: 100%;
  margin: 0 auto;
}

/* 加载中提示文字 */
.loading-tip {
  text-align: center;
  color: #6b7280;
  padding: 24px 0;
}

/* 空对话欢迎区居中卡片 */
.welcome-box {
  margin: auto;
  text-align: center;
  max-width: 560px;
  padding: 20px 0;
}

/* 欢迎图标 */
.welcome-icon {
  font-size: 42px;
  margin-bottom: 8px;
}

/* 欢迎副标题说明 */
.welcome-sub {
  color: #6b7280;
  font-size: 14px;
  line-height: 1.6;
  margin: 8px 0 20px;
}

/* 快捷提问按钮组 */
.quick-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

/* 单个快捷提问胶囊按钮 */
.quick-btn {
  padding: 10px 14px;
  border-radius: 10px;
  border: 1px solid #e5e7eb;
  background: #ffffff;
  color: #374151;
  font-size: 13px;
  text-align: left;
  cursor: pointer;
  transition: all 0.15s;
}

/* 鼠标悬停快捷提问胶囊的高亮效果 */
.quick-btn:hover {
  border-color: #93c5fd;
  background: #eff6ff;
  color: #1d4ed8;
}

/* 消息气泡列表 */
.message-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

/* 单条消息行（默认靠左） */
.msg-row {
  display: flex;
}

/* 用户消息行靠右对齐 */
.msg-row.user {
  justify-content: flex-end;
}

/* 聊天气泡卡片 */
.msg-bubble {
  max-width: 82%;
  padding: 12px 16px;
  border-radius: 12px;
  background: #ffffff;
  border: 1px solid #e5e7eb;
}

/* 用户消息气泡采用浅蓝底色区分 */
.msg-row.user .msg-bubble {
  background: #eff6ff;
  border-color: #bfdbfe;
}

/* 角色标签小字 */
.msg-role {
  font-size: 12px;
  color: #6b7280;
  margin-bottom: 6px;
}

/* 用户纯文本消息样式 */
.msg-text {
  white-space: pre-wrap;
  line-height: 1.7;
  font-size: 14px;
  word-break: break-word;
}

/* AI 刚收到问题等待首字时的提示 */
.thinking {
  color: #9ca3af;
  font-size: 14px;
}

/* AI 回答底部工具栏 */
.msg-actions {
  margin-top: 8px;
  padding-top: 6px;
  border-top: 1px solid #f3f4f6;
  display: flex;
  justify-content: flex-end;
}

/* Markdown 富文本排版样式（:deep 让 scoped 样式穿透作用到 v-html 生成的内部标签） */
.markdown-body {
  font-size: 14px;
  line-height: 1.75;
  word-break: break-word;
}

.markdown-body :deep(p) {
  margin: 0 0 10px;
}

.markdown-body :deep(p:last-child) {
  margin-bottom: 0;
}

.markdown-body :deep(h1),
.markdown-body :deep(h2),
.markdown-body :deep(h3) {
  margin: 14px 0 8px;
  line-height: 1.4;
}

.markdown-body :deep(ul),
.markdown-body :deep(ol) {
  padding-left: 20px;
  margin: 6px 0 10px;
}

.markdown-body :deep(blockquote) {
  margin: 8px 0;
  padding: 6px 12px;
  border-left: 3px solid #93c5fd;
  background: #f9fafb;
  color: #4b5563;
}

.markdown-body :deep(code) {
  background: #f3f4f6;
  padding: 2px 5px;
  border-radius: 4px;
  font-family: Consolas, monospace;
  font-size: 13px;
}

.markdown-body :deep(pre) {
  background: #1f2937;
  color: #f9fafb;
  padding: 12px 14px;
  border-radius: 8px;
  overflow-x: auto;
  margin: 10px 0;
}

.markdown-body :deep(pre code) {
  background: transparent;
  color: inherit;
  padding: 0;
}

.markdown-body :deep(table) {
  border-collapse: collapse;
  width: 100%;
  margin: 10px 0;
}

.markdown-body :deep(th),
.markdown-body :deep(td) {
  border: 1px solid #e5e7eb;
  padding: 6px 10px;
  text-align: left;
}

/* 底部输入区域外框 */
.chat-footer {
  background: #ffffff;
  border-top: 1px solid #e5e7eb;
  padding: 14px 20px;
}

/* 底部输入框与操作按钮居中容器 */
.input-wrap {
  max-width: 840px;
  margin: 0 auto;
  display: flex;
  gap: 10px;
  align-items: flex-end;
}
</style>
