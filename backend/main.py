# 后端主入口：定义 FastAPI 应用和全部 HTTP 接口
import json

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from openai import OpenAI
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from config import AI_API_KEY, AI_BASE_URL, AI_MODEL
from database import DocumentDB, MessageDB, SessionDB, SessionLocal
from doc_parser import extract_text
from rag import build_doc_context

# 创建 FastAPI 应用实例
app = FastAPI(title="AI 文档问答助手")

# 配置跨域中间件（CORS），允许前端开发服务器请求后端接口
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# 1. 健康检查接口：前端启动时调用，检查后端状态及 API Key 是否已配置
@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "ai_configured": bool(AI_API_KEY),
        "model": AI_MODEL,
    }


# 2. AI 连通性测试接口：真正发一次简单提问给大模型，确认配置正确
@app.get("/api/ai/ping")
def ai_ping():
    # 未配置 API Key 时直接返回 400 错误提示
    if not AI_API_KEY:
        raise HTTPException(status_code=400, detail="还没有在 backend/.env 里填写 AI_API_KEY")

    # 使用 OpenAI 兼容 SDK 初始化大模型客户端
    client = OpenAI(api_key=AI_API_KEY, base_url=AI_BASE_URL)
    try:
        # 发送一条测试消息给大模型
        resp = client.chat.completions.create(
            model=AI_MODEL,
            messages=[{"role": "user", "content": "用一句话做个自我介绍"}],
        )
    except Exception as e:
        # 捕获网络、密钥或模型名错误，返回 502 及详细报错信息
        raise HTTPException(status_code=502, detail=f"调用 AI 失败：{e}")

    # 取出大模型生成的回复文本返回给前端
    return {"reply": resp.choices[0].message.content}


# ========== 第 2 关：文档上传与管理接口 ==========


# 将数据库文档对象转成列表摘要字典（只带前 120 字预览，避免列表接口传输几万字全文）
def doc_to_summary(doc: DocumentDB) -> dict:
    return {
        "id": doc.id,
        "filename": doc.filename,
        "char_count": doc.char_count,
        "preview": doc.content[:120],
        "created_at": doc.created_at,
    }


# 3. 上传并解析文档接口（UploadFile 是 FastAPI 专门接收上传文件的参数类型）
@app.post("/api/documents")
async def upload_document(file: UploadFile = File(...)):
    # 获取原始文件名，若为空则使用默认名称
    filename = file.filename or "未命名文档.txt"
    # 异步读取前端传来的文件二进制内容
    raw_bytes = await file.read()

    # 调用解析模块提取纯文本，遇到格式或内容错误时返回 400 给前端
    try:
        content = extract_text(filename, raw_bytes)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"解析文件失败：{e}")

    # 打开数据库会话，将解析后的文档内容保存到 SQLite
    with SessionLocal() as db:
        doc = DocumentDB(
            filename=filename,
            content=content,
            char_count=len(content),
        )
        # 加入待保存队列
        db.add(doc)
        # 提交事务，真正写入磁盘文件
        db.commit()
        # 刷新对象，拿到数据库自动生成的 id 和 created_at
        db.refresh(doc)
        return doc_to_summary(doc)


# 4. 查询文档列表接口（按上传时间由新到旧排序）
@app.get("/api/documents")
def list_documents():
    with SessionLocal() as db:
        docs = db.scalars(select(DocumentDB).order_by(DocumentDB.id.desc())).all()
        return [doc_to_summary(d) for d in docs]


# 5. 查询单篇文档完整内容接口（供前端点击文件名时弹窗预览）
@app.get("/api/documents/{doc_id}")
def get_document(doc_id: int):
    with SessionLocal() as db:
        # 按主键 id 查找文档
        doc = db.get(DocumentDB, doc_id)
        if not doc:
            raise HTTPException(status_code=404, detail="文档不存在")
        return {
            "id": doc.id,
            "filename": doc.filename,
            "content": doc.content,
            "char_count": doc.char_count,
            "created_at": doc.created_at,
        }


# 6. 删除文档接口
@app.delete("/api/documents/{doc_id}")
def delete_document(doc_id: int):
    with SessionLocal() as db:
        # 先查找目标文档，不存在则返回 404
        doc = db.get(DocumentDB, doc_id)
        if not doc:
            raise HTTPException(status_code=404, detail="文档不存在")
        # 从数据库中删除并提交保存
        db.delete(doc)
        db.commit()
        return {"message": "删除成功"}


# ========== 第 3 关：会话与消息管理接口（多表关联） ==========


# 新建或重命名会话时的请求体模型
class SessionInput(BaseModel):
    # 会话标题（1 ~ 100 字，不传时默认叫“新对话”）
    title: str = Field(default="新对话", min_length=1, max_length=100)


# 7. 查询全部会话列表（按最新创建倒序，并附带每个会话里的消息总条数）
@app.get("/api/sessions")
def list_sessions():
    with SessionLocal() as db:
        # 查出所有会话
        sessions = db.scalars(select(SessionDB).order_by(SessionDB.id.desc())).all()
        # 一次性按 session_id 分组统计各会话的消息条数，避免循环里反复查库
        counts = dict(
            db.execute(
                select(MessageDB.session_id, func.count(MessageDB.id)).group_by(
                    MessageDB.session_id
                )
            ).all()
        )
        return [
            {
                "id": s.id,
                "title": s.title,
                "message_count": counts.get(s.id, 0),
                "created_at": s.created_at,
            }
            for s in sessions
        ]


# 8. 新建一个聊天会话
@app.post("/api/sessions")
def create_session(body: SessionInput | None = None):
    # 若前端未传请求体，则使用默认标题“新对话”
    title = body.title.strip() if body and body.title.strip() else "新对话"
    with SessionLocal() as db:
        session = SessionDB(title=title)
        db.add(session)
        db.commit()
        db.refresh(session)
        return {
            "id": session.id,
            "title": session.title,
            "message_count": 0,
            "created_at": session.created_at,
        }


# 9. 重命名指定会话的标题
@app.patch("/api/sessions/{session_id}")
def rename_session(session_id: int, body: SessionInput):
    with SessionLocal() as db:
        session = db.get(SessionDB, session_id)
        if not session:
            raise HTTPException(status_code=404, detail="会话不存在")
        # 更新标题并提交保存
        session.title = body.title.strip()
        db.commit()
        db.refresh(session)
        return {
            "id": session.id,
            "title": session.title,
            "created_at": session.created_at,
        }


# 10. 删除指定会话（因为设置了 cascade 级联删除，该会话下的全部消息也会自动一起删掉）
@app.delete("/api/sessions/{session_id}")
def delete_session(session_id: int):
    with SessionLocal() as db:
        session = db.get(SessionDB, session_id)
        if not session:
            raise HTTPException(status_code=404, detail="会话不存在")
        db.delete(session)
        db.commit()
        return {"message": "会话已删除"}


# 11. 查询某个会话下的全部历史消息（按发言先后顺序排列）
@app.get("/api/sessions/{session_id}/messages")
def list_session_messages(session_id: int):
    with SessionLocal() as db:
        # 先确认该会话存在，避免返回误导性的空列表
        session = db.get(SessionDB, session_id)
        if not session:
            raise HTTPException(status_code=404, detail="会话不存在")
        # 按外键 session_id 过滤，并按 id 升序排列还原聊天顺序
        msgs = db.scalars(
            select(MessageDB)
            .where(MessageDB.session_id == session_id)
            .order_by(MessageDB.id.asc())
        ).all()
        return [
            {
                "id": m.id,
                "session_id": m.session_id,
                "role": m.role,
                "content": m.content,
                "created_at": m.created_at,
            }
            for m in msgs
        ]


# ========== 第 4 关：AI 流式文档问答接口（SSE 打字机） ==========


# 发送聊天提问时的请求体模型
class ChatRequest(BaseModel):
    # 用户输入的提问内容（不能为空）
    question: str = Field(..., min_length=1, max_length=4000)
    # 本次提问要参考的文档 ID 列表（可为空，表示普通聊天）
    doc_ids: list[int] = Field(default_factory=list)


# 将字典打包成标准 SSE 数据帧格式（以 "data: " 开头，两个换行符结尾）
def sse_pack(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


# 12. 在指定会话中发起 AI 流式问答（结合选中文档内容，逐字推送回答并保存历史）
@app.post("/api/sessions/{session_id}/chat")
def chat_stream(session_id: int, body: ChatRequest):
    # 先校验是否已配置大模型 API Key
    if not AI_API_KEY:
        raise HTTPException(status_code=400, detail="还没有在 backend/.env 里填写 AI_API_KEY")

    question = body.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="提问内容不能为空")

    # 读取会话、保存用户提问、获取最近历史记录和选中文档
    with SessionLocal() as db:
        session = db.get(SessionDB, session_id)
        if not session:
            raise HTTPException(status_code=404, detail="会话不存在")

        # 先查询该会话最近 10 条历史消息，作为多轮对话记忆
        recent_msgs = db.scalars(
            select(MessageDB)
            .where(MessageDB.session_id == session_id)
            .order_by(MessageDB.id.desc())
            .limit(10)
        ).all()
        # 翻转为从旧到新的时间顺序
        recent_msgs.reverse()

        # 把当前用户提问先存入 messages 表
        user_msg = MessageDB(session_id=session_id, role="user", content=question)
        db.add(user_msg)

        # 如果是该会话的第一条消息且标题仍是“新对话”，自动用提问前 18 字命名
        if len(recent_msgs) == 0 and session.title == "新对话":
            session.title = question[:18] + ("..." if len(question) > 18 else "")

        # 根据前端勾选的 doc_ids 查询对应的参考文档
        docs = []
        if body.doc_ids:
            docs = db.scalars(
                select(DocumentDB).where(DocumentDB.id.in_(body.doc_ids))
            ).all()

        db.commit()

    # 调用 rag.py 拼接参考文档上下文
    doc_context = build_doc_context(docs, question)

    # 组装发给大模型的 system 系统提示词
    if doc_context:
        system_prompt = (
            "你是一个专业的文档问答助手。请优先依据下方【参考文档】回答用户的问题，"
            "回答清晰有条理，尽量标明依据来自哪篇文档；如果文档里没有相关内容，请如实说明。\n\n"
            f"{doc_context}"
        )
    else:
        system_prompt = "你是一个友好、专业、简洁的中文 AI 助手。"

    # 构造完整的对话消息列表（系统提示 + 历史多轮消息 + 当前提问）
    llm_messages = [{"role": "system", "content": system_prompt}]
    for m in recent_msgs:
        llm_messages.append({"role": m.role, "content": m.content})
    llm_messages.append({"role": "user", "content": question})

    # 定义流式生成器：大模型每吐出一小段文字，立刻 yield 推送给前端
    def event_generator():
        client = OpenAI(api_key=AI_API_KEY, base_url=AI_BASE_URL)
        full_reply_parts: list[str] = []

        try:
            # 开启 stream=True，让大模型流式分块返回，而不是等整段写完
            stream = client.chat.completions.create(
                model=AI_MODEL,
                messages=llm_messages,
                stream=True,
            )
            for chunk in stream:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta.content
                if delta:
                    full_reply_parts.append(delta)
                    # 推送单个文字片段给前端
                    yield sse_pack({"type": "chunk", "content": delta})

            # 流式生成完成后，把完整 AI 回复存入 messages 表
            full_reply = "".join(full_reply_parts).strip()
            if full_reply:
                with SessionLocal() as db:
                    db.add(
                        MessageDB(
                            session_id=session_id,
                            role="assistant",
                            content=full_reply,
                        )
                    )
                    db.commit()

            # 通知前端本次回答已全部输出完毕
            yield sse_pack({"type": "done"})
        except Exception as e:
            # 流式传输过程中如果发生异常，把错误信息通过事件发给前端提示
            yield sse_pack({"type": "error", "message": f"生成失败：{e}"})

    # 返回 SSE 流式响应，禁用缓存与代理缓冲确保前端实时逐字收到数据
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
