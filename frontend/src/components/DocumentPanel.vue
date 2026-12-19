<template>
  <div class="doc-panel">
    <div class="panel-header">
      <span class="panel-title">我的文档库（已选 {{ selectedIds.length }}）</span>
      <!-- el-upload：选择文件后交给自定义的 handleUpload 函数处理 -->
      <el-upload
        :http-request="handleUpload"
        :show-file-list="false"
        accept=".txt,.md,.pdf"
      >
        <el-button type="primary" size="small" :loading="uploading">+ 上传文档</el-button>
      </el-upload>
    </div>

    <div class="doc-list">
      <el-empty
        v-if="docs.length === 0"
        description="上传 .txt / .md / .pdf"
        :image-size="52"
      />

      <div v-for="doc in docs" :key="doc.id" class="doc-item">
        <!-- 勾选框：勾选后第 4 关提问时会自动参考这篇文档 -->
        <el-checkbox
          :model-value="selectedIds.includes(doc.id)"
          @change="(checked) => toggleSelect(doc.id, checked)"
        />
        <div class="doc-info" @click="previewDoc(doc.id)" title="点击查看解析后的全文">
          <div class="doc-name">{{ doc.filename }}</div>
          <div class="doc-meta">{{ doc.char_count }} 字</div>
        </div>
        <el-button link type="danger" size="small" @click="removeDoc(doc)">删</el-button>
      </div>
    </div>

    <!-- 预览解析内容弹窗 -->
    <el-dialog
      v-model="previewVisible"
      :title="previewData ? `${previewData.filename}（${previewData.char_count} 字）` : '文档预览'"
      width="640px"
    >
      <div class="preview-content">{{ previewData?.content }}</div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import axios from 'axios'
import { ElMessage, ElMessageBox } from 'element-plus'

// 1. 子组件接收父组件传来的数据（props）
const props = defineProps({
  selectedIds: {
    type: Array,
    default: () => [],
  },
})

// 2. 子组件向父组件发通知（emit），通知它更新 selectedIds
const emit = defineEmits(['update:selectedIds'])

const docs = ref([])
const uploading = ref(false)
const previewVisible = ref(false)
const previewData = ref(null)

// 获取文档列表
async function loadDocs() {
  const res = await axios.get('/api/documents')
  docs.value = res.data
}

// 上传文档：传文件必须用 FormData，不能直接传普通 JSON 对象！
async function handleUpload({ file }) {
  uploading.value = true
  try {
    const formData = new FormData()
    formData.append('file', file) // 字段名 'file' 对应后端 upload_document(file: UploadFile)

    const res = await axios.post('/api/documents', formData)
    ElMessage.success(`已解析《${res.data.filename}》，共 ${res.data.char_count} 字`)
    await loadDocs()

    // 上传成功后自动勾选这篇新文档
    if (!props.selectedIds.includes(res.data.id)) {
      emit('update:selectedIds', [...props.selectedIds, res.data.id])
    }
  } catch (err) {
    ElMessage.error(err.response?.data?.detail || '上传失败')
  } finally {
    uploading.value = false
  }
}

// 勾选/取消勾选文档
function toggleSelect(id, checked) {
  const next = checked
    ? [...props.selectedIds, id]
    : props.selectedIds.filter((item) => item !== id)
  emit('update:selectedIds', next)
}

// 点击文件名查看解析后的全文
async function previewDoc(id) {
  const res = await axios.get(`/api/documents/${id}`)
  previewData.value = res.data
  previewVisible.value = true
}

// 删除文档
async function removeDoc(doc) {
  try {
    await ElMessageBox.confirm(`确定删除《${doc.filename}》吗？`, '删除文档', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消',
    })
  } catch {
    return
  }
  await axios.delete(`/api/documents/${doc.id}`)
  // 如果这篇文档原本被勾选了，同时从已选列表移掉
  emit(
    'update:selectedIds',
    props.selectedIds.filter((id) => id !== doc.id)
  )
  ElMessage.success('已删除')
  await loadDocs()
}

onMounted(loadDocs)
</script>

<style scoped>
.doc-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}

.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}

.panel-title {
  font-size: 13px;
  font-weight: 600;
  color: #374151;
}

.doc-list {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.doc-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 8px;
  border-radius: 8px;
  background: #f9fafb;
}

.doc-item:hover {
  background: #eff6ff;
}

.doc-info {
  flex: 1;
  min-width: 0;
  cursor: pointer;
}

.doc-name {
  font-size: 13px;
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.doc-meta {
  font-size: 11px;
  color: #6b7280;
}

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
