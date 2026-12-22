# 📚 个人 AI 文档问答助手（AI Document QA Assistant）

一个基于 **Vue 3 + FastAPI + SQLite** 的前后端分离个人 AI 文档问答系统。支持上传本地 `.txt` / `.md` / `.pdf` 文档，勾选参考资料后以 **SSE 打字机流式方式** 与大模型进行多轮对话，并自动持久化保存全部文档与历史会话记录。

---

## ✨ 核心功能

- **📄 文档上传与解析**
  - 支持上传 `.txt`、`.md`、`.pdf` 文档（单文件上限 10 MB），自动兼容 UTF-8 与 Windows 常见 GBK 编码。
  - 点击文件名可弹窗预览提取后的全文及字数统计，支持勾选多篇文档作为当前提问的参考上下文。
- **🔍 轻量级文档检索（Mini RAG）**
  - 选中文档总字数 ≤ 6000 字时直传全文，保证信息零损失；
  - 超长文档自动按段落切块并按关键词匹配打分，挑出最相关片段拼入提示词。
- **💬 多会话管理与持久化**
  - 支持新建、切换、重命名、删除会话；首条提问自动截取内容作为会话标题。
  - 底层采用 SQLite 多表外键关联（`sessions` ↔ `messages`），删除会话时自动级联清理关联聊天记录，支持多轮上下文记忆。
- **⚡ 流式打字机问答与专业交互**
  - 后端使用 FastAPI `StreamingResponse` + SSE 推送，前端使用原生 `fetch` 实时逐字渲染。
  - 接入 `marked` 安全渲染 Markdown 富文本（标题、列表、表格、深色代码块），防原始 HTML/XSS 注入。
  - 内置 **随时停止生成（`AbortController`）**、**一键复制回答**、**快捷示例提问**。

---

## 🛠️ 技术栈

| 模块 | 技术选型 |
| :--- | :--- |
| **前端** | Vue 3 (`<script setup>`)、Vite、Element Plus、Axios、Marked |
| **后端** | Python 3.10+、FastAPI、Uvicorn、Pydantic、pypdf、OpenAI SDK |
| **数据库** | SQLite + SQLAlchemy 2.0（ORM 外键关联与级联删除） |
| **大模型接入** | 任意兼容 OpenAI Chat Completions 协议的平台（DeepSeek、通义千问、智谱、Kimi、OpenAI 等） |

---

## 📁 项目结构

```text
aiwenda/
├── README.md                          # 项目说明文档
├── .gitignore                         # 已忽略 .env、*.db、node_modules 等敏感/产物文件
├── backend/                           # FastAPI 后端目录
│   ├── .env.example                   # 环境变量配置模板
│   ├── requirements.txt               # Python 依赖清单
│   ├── config.py                      # 读取 .env 中的大模型配置
│   ├── database.py                    # SQLite 连接与 3 张表模型（documents / sessions / messages）
│   ├── doc_parser.py                  # .txt / .md / .pdf 文本提取与校验
│   ├── rag.py                         # 轻量文档切块与关键词检索
│   └── main.py                        # FastAPI 入口与全部 12 个 HTTP / SSE 接口
└── frontend/                          # Vue 3 + Vite 前端目录
    ├── package.json                   # 前端依赖配置
    ├── vite.config.js                 # 开发服务器与 /api 代理转发配置
    └── src/
        ├── main.js                    # 应用入口，全局注册 Element Plus 中文包
        ├── style.css                  # 全局基础样式
        ├── App.vue                    # 顶层左右分栏总控布局
        └── components/
            ├── DocumentPanel.vue      # 左侧上：文档上传、勾选、预览、删除
            ├── SessionList.vue        # 左侧下：历史会话新建、切换、改名、删除
            └── ChatBox.vue            # 右侧主区：Markdown 流式聊天、停止生成、复制
```

---

## 🚀 快速开始

### 环境要求

- **Python** 3.10 及以上
- **Node.js** 18 及以上

### 第 1 步：配置大模型 API Key

在 `backend/` 目录下将 `.env.example` 复制为 `.env`：

```powershell
# Windows PowerShell
Copy-Item backend\.env.example backend\.env
```

```bash
# macOS / Linux
cp backend/.env.example backend/.env
```

打开 `backend/.env`，填入你所使用平台的 **OpenAI 兼容接口地址**、**API Key** 和 **模型 ID**：

```env
AI_API_KEY=sk-你的API_Key
AI_BASE_URL=https://api.deepseek.com
AI_MODEL=deepseek-chat
```

> **提示**：`.env` 已被写入 `.gitignore`，不会随代码上传至 GitHub。如使用通义千问、智谱、Kimi 等平台，请务必填写对应文档中的 **OpenAI 兼容模式 Base URL** 及准确的模型代码（如 `qwen-plus`）。

---

### 第 2 步：启动后端

推荐在独立的虚拟环境或 Conda 环境中安装依赖：

```powershell
cd backend
pip install -r requirements.txt
python -m uvicorn main:app --reload
```

启动成功后：
- 后端地址：`http://127.0.0.1:8000`
- 自动生成的 Swagger 交互接口文档：`http://127.0.0.1:8000/docs`
- 首次启动会自动在 `backend/` 下创建 `aiwenda.db` SQLite 数据库文件。

---

### 第 3 步：启动前端（新开一个终端窗口）

```powershell
cd frontend
npm install
npm run dev
```

打开浏览器访问 **`http://localhost:5173`**，看到右上角绿色 **「AI 就绪」** 标签即可开始上传文档并提问。

---

## 🗄️ 数据库与 API 一览

### 数据表关系

- **`documents`**：存储上传文档的文件名、全文正文（`Text`）、字数与上传时间。
- **`sessions`**：存储会话标题与创建时间。
- **`messages`**：通过外键 `session_id -> sessions.id` 与会话表构成**一对多关系**，按时间顺序保存 `user` / `assistant` 聊天记录；删除会话时触发级联删除。

### 接口清单

| 方法 | 路径 | 说明 |
| :--- | :--- | :--- |
| `GET` | `/api/health` | 检查后端健康状态及 API Key 配置状态 |
| `GET` | `/api/ai/ping` | 发起一次简单提问测试大模型连通性 |
| `POST` | `/api/documents` | 上传并解析 `.txt` / `.md` / `.pdf` 文档（`multipart/form-data`，字段名 `file`） |
| `GET` | `/api/documents` | 获取已上传文档摘要列表 |
| `GET` | `/api/documents/{doc_id}` | 获取单篇文档的完整解析正文 |
| `DELETE` | `/api/documents/{doc_id}` | 删除指定文档 |
| `GET` | `/api/sessions` | 获取会话列表及各自的消息条数 |
| `POST` | `/api/sessions` | 新建会话 |
| `PATCH` | `/api/sessions/{session_id}` | 重命名会话标题 |
| `DELETE` | `/api/sessions/{session_id}` | 删除会话（级联删除关联消息） |
| `GET` | `/api/sessions/{session_id}/messages` | 获取指定会话的全部历史聊天记录 |
| `POST` | `/api/sessions/{session_id}/chat` | 发起流式文档问答（返回 `text/event-stream` SSE 数据流） |

---

## ❓ 常见问题排查

1. **修改 `backend/.env` 后右上角仍提示未配置或仍是旧模型？**
   `uvicorn --reload` 只监听 `.py` 代码变更，修改 `.env` 后需在后端终端按 `Ctrl + C` 停止并重新启动一次。
2. **调用大模型返回 `404 - Not support`？**
   检查 `AI_BASE_URL` 是否误填成 Anthropic 协议地址（本程序使用 OpenAI SDK，需填写平台提供的 OpenAI 兼容 URL），并确认 `AI_MODEL` 为模型 ID（不含空格）而非网页展示名称。
3. **上传 PDF 提示“未能从文件中提取到文字”？**
   纯图片扫描版 PDF 不含文本层，目前 `pypdf` 仅支持含可选中文字的 PDF；如需支持扫描件，可自行扩展 OCR（如 PaddleOCR）。

---

## 💡 后续可扩展方向

- 支持更多文档格式（如 Word `.docx`、Excel `.xlsx`）
- 引入 Embedding 向量检索替换关键词切块检索，提升长文档语义召回精度
- 增加用户注册与 JWT 登录鉴权，支持多账号数据隔离
- 导出对话记录为 Markdown 文件
