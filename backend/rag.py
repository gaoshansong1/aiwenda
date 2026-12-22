# 轻量文档检索模块（Mini RAG）：把用户勾选的文档切块并挑选与问题最相关的片段喂给大模型
import re

# 选中文档总字数不超过此阈值时，直接把全文传给大模型（最完整准确）
DIRECT_PASS_LIMIT = 6000

# 长文档切块时，每块的目标字符数
CHUNK_SIZE = 500

# 检索长文档时，最多挑选多少个最相关的片段拼进提示词
TOP_K_CHUNKS = 6


# 将单篇长文本按段落拆分成长度不超过 CHUNK_SIZE 的小块
def split_into_chunks(text: str, chunk_size: int = CHUNK_SIZE) -> list[str]:
    # 先按换行符分段，过滤空行
    paragraphs = [p.strip() for p in text.splitlines() if p.strip()]
    chunks: list[str] = []
    buffer = ""

    for para in paragraphs:
        # 单个超长段落直接按固定长度切分
        if len(para) > chunk_size:
            if buffer:
                chunks.append(buffer)
                buffer = ""
            for i in range(0, len(para), chunk_size):
                chunks.append(para[i : i + chunk_size])
            continue

        # 当前缓存拼上这段还不超长，就合并在一起
        if len(buffer) + len(para) + 1 <= chunk_size:
            buffer = f"{buffer}\n{para}" if buffer else para
        else:
            chunks.append(buffer)
            buffer = para

    # 把最后剩余的缓存加入结果
    if buffer:
        chunks.append(buffer)

    return chunks


# 从用户问题中提取检索用的中文双字词和英文单词
def extract_keywords(question: str) -> list[str]:
    # 提取长度至少为 2 的英文单词或数字
    words = re.findall(r"[a-zA-Z0-9]{2,}", question.lower())
    # 提取连续中文片段，并拆成 2 字切片用于模糊匹配（无需额外装分词库）
    cn_segments = re.findall(r"[\u4e00-\u9fff]+", question)
    for seg in cn_segments:
        if len(seg) <= 2:
            words.append(seg)
        else:
            for i in range(len(seg) - 1):
                words.append(seg[i : i + 2])
    # 去重后返回
    return list(dict.fromkeys(words))


# 根据选中的文档列表和用户提问，组装成喂给大模型的参考资料文本
def build_doc_context(docs: list, question: str) -> str:
    if not docs:
        return ""

    # 计算所有选中文档的总字数
    total_chars = sum(len(d.content) for d in docs)

    # 情况 1：总字数不多，直接把完整文档拼在一起，信息零损失
    if total_chars <= DIRECT_PASS_LIMIT:
        blocks = [f"【文档：{d.filename}】\n{d.content}" for d in docs]
        return "\n\n".join(blocks)

    # 情况 2：文档较长，先切块再按关键词命中次数挑出最相关的片段
    keywords = extract_keywords(question)
    scored_chunks: list[tuple[int, str, str]] = []

    for d in docs:
        for chunk in split_into_chunks(d.content):
            lower_chunk = chunk.lower()
            # 计算该片段命中了多少个关键词
            score = sum(lower_chunk.count(kw) for kw in keywords)
            scored_chunks.append((score, d.filename, chunk))

    # 按命中分数从高到低排序，取前 TOP_K_CHUNKS 个片段
    scored_chunks.sort(key=lambda item: item[0], reverse=True)
    selected = scored_chunks[:TOP_K_CHUNKS]

    # 如果所有片段分数都为 0（比如用户问“总结全文”），则从每篇文档开头各取一段
    if selected and selected[0][0] == 0:
        fallback = []
        for d in docs:
            first_chunks = split_into_chunks(d.content)[:2]
            fallback.append(f"【文档：{d.filename}（开头摘录）】\n" + "\n".join(first_chunks))
        return "\n\n".join(fallback)

    blocks = [f"【文档：{fname}（相关片段）】\n{chunk}" for _, fname, chunk in selected]
    return "\n\n".join(blocks)
