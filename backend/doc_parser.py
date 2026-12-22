# 文档解析模块：负责把上传的 .txt / .md / .pdf 二进制内容转成纯文本
import io
from pathlib import Path

from pypdf import PdfReader

# 允许上传的文件后缀集合
ALLOWED_EXTENSIONS = {".txt", ".md", ".pdf"}

# 单个文件允许的最大体积（10 MB）
MAX_FILE_SIZE = 10 * 1024 * 1024


# 校验文件并提取其中的纯文本内容
def extract_text(filename: str, raw_bytes: bytes) -> str:
    # 校验文件大小是否超限
    if len(raw_bytes) > MAX_FILE_SIZE:
        raise ValueError("文件不能超过 10 MB")

    # 提取小写的文件扩展名并校验是否在允许范围内
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"暂不支持 {ext or '未知'} 格式，仅支持 .txt / .md / .pdf")

    # 文本类文件（.txt / .md）直接按字符编码解码
    if ext in {".txt", ".md"}:
        # 优先尝试 UTF-8 解码，失败时回退 GBK（兼容 Windows 记事本默认编码）
        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            text = raw_bytes.decode("gbk", errors="ignore")
    else:
        # PDF 文件：用 BytesIO 把内存字节包装成“虚拟文件”交给 pypdf 读取
        reader = PdfReader(io.BytesIO(raw_bytes))
        # 逐页提取每一页的文字内容
        pages = [page.extract_text() or "" for page in reader.pages]
        # 去掉空白页，并将各页文字用空行拼接成完整文本
        text = "\n\n".join(p.strip() for p in pages if p.strip())

    # 去除首尾多余空白字符
    text = text.strip()
    # 如果最终没有提取出任何文字，抛出友好提示
    if not text:
        raise ValueError("未能从文件中提取到文字（如果是纯图片扫描版 PDF，暂无法直接提取）")

    return text
