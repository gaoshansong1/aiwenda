<template>
  <!-- 文档库子组件根容器 -->
  <div class="doc-panel">
    <!-- 面板顶部：左侧显示已选文档数，右侧放置上传按钮 -->
    <div class="panel-header">
      <span class="panel-title">我的文档库（已选 {{ selectedIds.length }}）</span>
      <!-- 上传组件：选择文件后由自定义方法 handleUpload 接管上传，不展示默认文件列表 -->
      <el-upload
        :http-request="handleUpload"
        :show-file-list="false"
        accept=".txt,.md,.pdf"
      >
        <el-button type="primary" size="small" :loading="uploading">+ 上传文档</el-button>
      </el-upload>
    </div>

    <!-- 已上传文档滚动列表 -->
    <div class="doc-list">
      <!-- 列表为空时显示引导空状态 -->
      <el-empty
        v-if="docs.length === 0"
        description="上传 .txt / .md / .pdf"
        :image-size="52"
      />

      <!-- 循环渲染每一篇已上传文档 -->
      <div v-for="doc in docs" :key="doc.id" class="doc-item">
        <!-- 复选框：控制是否将这篇文档纳入提问参考范围 -->
        <el-checkbox
          :model-value="selectedIds.includes(doc.id)"
          @change="(checked) => toggleSelect(doc.id, checked)"
        />
        <!-- 文档标题与字数，点击弹出全文预览窗口 -->
        <div class="doc-info" @click="previewDoc(doc.id)" title="点击查看解析后的全文">
          <div class="doc-name">{{ doc.filename }}</div>
          <div class="doc-meta">{{ doc.char_count }} 字</div>
        </div>
        <!-- 删除当前文档按钮 -->
        <el-button link type="danger" size="small" @click="removeDoc(doc)">删</el-button>
      </div>
    </div>

    <!-- 文档全文预览弹窗 -->
    <el-dialog
      v-model="previewVisible"
      :title="previewData ? `${previewData.filename}（${previewData.char_count} 字）` : '文档预览'"
      width="640px"
    >
      <!-- 展示后端提取出来的纯文本全文 -->
      <div class="preview-content">{{ previewData?.content }}</div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import axios from 'axios'
import { ElMessage, ElMessageBox } from 'element-plus'

// 声明接收父组件传入的 props（只读，用于获取当前已勾选的文档 ID 列表）
const props = defineProps({
  selectedIds: {
    type: Array,
    default: () => [],
  },
})

// 声明向父组件发送的事件：更新已选文档 ID 列表、同步最新文档列表（供聊天区显示文档名）
const emit = defineEmits(['update:selectedIds', 'docs-loaded'])

// 从后端拉取到的文档摘要列表
const docs = ref([])

// 是否正在上传解析中（控制上传按钮加载状态）
const uploading = ref(false)

// 全文预览弹窗的显示开关
const previewVisible = ref(false)

// 当前正在预览的单篇文档完整数据
const previewData = ref(null)

// 向后端 GET /api/documents 拉取全部文档摘要列表，并同步通知父组件
async function loadDocs() {
  const res = await axios.get('/api/documents')
  docs.value = res.data
  emit('docs-loaded', docs.value)
}

// 自定义文件上传处理：上传二进制文件必须使用 FormData，不能直接发送 JSON
async function handleUpload({ file }) {
  uploading.value = true
  try {
    // 构造表单数据对象，字段名 'file' 必须与后端 upload_document(file: UploadFile) 一致
    const formData = new FormData()
    formData.append('file', file)

    // 发送 POST 请求上传并解析文档
    const res = await axios.post('/api/documents', formData)
    ElMessage.success(`已解析《${res.data.filename}》，共 ${res.data.char_count} 字`)
    await loadDocs()

    // 上传成功后自动勾选这篇新文档，通知父组件更新已选列表
    if (!props.selectedIds.includes(res.data.id)) {
      emit('update:selectedIds', [...props.selectedIds, res.data.id])
    }
  } catch (err) {
    ElMessage.error(err.response?.data?.detail || '上传失败')
  } finally {
    uploading.value = false
  }
}

// 切换单篇文档的勾选状态，并将新数组通过 emit 通知父组件
function toggleSelect(id, checked) {
  const next = checked
    ? [...props.selectedIds, id]
    : props.selectedIds.filter((item) => item !== id)
  emit('update:selectedIds', next)
}

// 请求单篇文档的完整正文并打开预览弹窗
async function previewDoc(id) {
  const res = await axios.get(`/api/documents/${id}`)
  previewData.value = res.data
  previewVisible.value = true
}

// 二次确认后删除指定文档
async function removeDoc(doc) {
  try {
    await ElMessageBox.confirm(`确定删除《${doc.filename}》吗？`, '删除文档', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消',
    })
  } catch {
    // 用户点击取消时直接退出，不执行删除
    return
  }

  // 调用后端删除接口
  await axios.delete(`/api/documents/${doc.id}`)

  // 如果该文档原本处于勾选状态，同步将其从父组件已选列表中移除
  emit(
    'update:selectedIds',
    props.selectedIds.filter((id) => id !== doc.id)
  )
  ElMessage.success('已删除')
  await loadDocs()
}

// 组件首次挂载完成后自动拉取文档列表
onMounted(loadDocs)
</script>

<style scoped>
/* 面板垂直弹性布局，确保内部列表能独立滚动 */
.doc-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}

/* 顶部标题与上传按钮左右对齐 */
.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}

/* 面板标题样式 */
.panel-title {
  font-size: 13px;
  font-weight: 600;
  color: #374151;
}

/* 文档列表可滚动容器 */
.doc-list {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

/* 单条文档卡片行 */
.doc-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 8px;
  border-radius: 8px;
  background: #f9fafb;
}

/* 鼠标悬停在文档行上时的高亮底色 */
.doc-item:hover {
  background: #eff6ff;
}

/* 文档名称与字数点击区域 */
.doc-info {
  flex: 1;
  min-width: 0;
  cursor: pointer;
}

/* 文件名超长时单行显示并用省略号截断 */
.doc-name {
  font-size: 13px;
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* 字数提示小字 */
.doc-meta {
  font-size: 11px;
  color: #6b7280;
}

/* 预览弹窗正文区：保留换行并支持独立滚动 */
.preview-content {
  max-height: 60vh;
  overflow-y: auto;
  white-space: pre-wrap;
  line-height: 1.7;
  font-size: 14px;
  background: #f9fafb;
  padding: 14px;
  border-radius: 8px;
}
</style>
