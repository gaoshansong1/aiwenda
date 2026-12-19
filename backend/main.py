from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from openai import OpenAI
from sqlalchemy import select

from config import AI_API_KEY, AI_BASE_URL, AI_MODEL
from database import DocumentDB, SessionLocal
from doc_parser import extract_text

app = FastAPI(title="AI 文档问答助手")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# 1. 健康检查：前端打开页面时调用，看后端在不在、Key 有没有配
@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "ai_configured": bool(AI_API_KEY),
        "model": AI_MODEL,
    }


# 2. 测试 AI 连通性：真正调用一次大模型，确认 Key、地址、模型名都填对了
@app.get("/api/ai/ping")
def ai_ping():
    if not AI_API_KEY:
        raise HTTPException(status_code=400, detail="还没有在 backend/.env 里填写 AI_API_KEY")

    client = OpenAI(api_key=AI_API_KEY, base_url=AI_BASE_URL)
    try:
        resp = client.chat.completions.create(
            model=AI_MODEL,
            messages=[{"role": "user", "content": "用一句话做个自我介绍"}],
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"调用 AI 失败：{e}")

    return {"reply": resp.choices[0].message.content}


# ========== 第 2 关：文档上传与管理接口 ==========


def doc_to_summary(doc: DocumentDB) -> dict:
    """列表接口只返回摘要信息，不把几万字正文全传给前端，节省流量"""
    return {
        "id": doc.id,
        "filename": doc.filename,
        "char_count": doc.char_count,
        "preview": doc.content[:120],
        "created_at": doc.created_at,
    }


# 3. 上传并解析文档（UploadFile 是 FastAPI 专门接收上传文件的类型）
@app.post("/api/documents")
async def upload_document(file: UploadFile = File(...)):
    filename = file.filename or "未命名文档.txt"
    raw_bytes = await file.read()  # 异步读取前端传来的文件二进制内容

    try:
        content = extract_text(filename, raw_bytes)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"解析文件失败：{e}")

    with SessionLocal() as db:
        doc = DocumentDB(
            filename=filename,
            content=content,
            char_count=len(content),
        )
        db.add(doc)
        db.commit()
        db.refresh(doc)
        return doc_to_summary(doc)


# 4. 查看所有已上传文档列表
@app.get("/api/documents")
def list_documents():
    with SessionLocal() as db:
        docs = db.scalars(select(DocumentDB).order_by(DocumentDB.id.desc())).all()
        return [doc_to_summary(d) for d in docs]


# 5. 查看单篇文档的完整解析内容（供前端点击预览）
@app.get("/api/documents/{doc_id}")
def get_document(doc_id: int):
    with SessionLocal() as db:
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


# 6. 删除文档
@app.delete("/api/documents/{doc_id}")
def delete_document(doc_id: int):
    with SessionLocal() as db:
        doc = db.get(DocumentDB, doc_id)
        if not doc:
            raise HTTPException(status_code=404, detail="文档不存在")
        db.delete(doc)
        db.commit()
        return {"message": "删除成功"}
