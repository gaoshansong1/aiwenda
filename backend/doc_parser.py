"""文档解析模块：负责把上传的 .txt / .md / .pdf 字节流转成纯文本"""
import io
from pathlib import Path

from pypdf import PdfReader

ALLOWED_EXTENSIONS = {".txt", ".md", ".pdf"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 最大允许上传 10 MB


def extract_text(filename: str, raw_bytes: bytes) -> str:
    if len(raw_bytes) > MAX_FILE_SIZE:
        raise ValueError("文件不能超过 10 MB")

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"暂不支持 {ext or '未知'} 格式，仅支持 .txt / .md / .pdf")

    if ext in {".txt", ".md"}:
        # 优先按 UTF-8 解码，失败时回退 GBK（兼容 Windows 记事本默认编码）
        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            text = raw_bytes.decode("gbk", errors="ignore")
    else:
        # PDF：把内存字节包装成“虚拟文件”交给 pypdf 逐页提取文字
        reader = PdfReader(io.BytesIO(raw_bytes))
        pages = [page.extract_text() or "" for page in reader.pages]
        text = "\n\n".join(p.strip() for p in pages if p.strip())

    text = text.strip()
    if not text:
        raise ValueError("未能从文件中提取到文字（如果是纯图片扫描版 PDF，暂无法直接提取）")

    return text
