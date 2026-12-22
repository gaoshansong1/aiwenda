# 数据库配置与数据表模型定义（使用 SQLite + SQLAlchemy 2.0）
from datetime import datetime

from sqlalchemy import ForeignKey, Integer, String, Text, create_engine
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
    sessionmaker,
)

# 创建数据库引擎：数据保存在当前目录的 aiwenda.db 文件中
# check_same_thread=False 是 SQLite 配合 FastAPI 多线程处理请求时的固定配置
engine = create_engine(
    "sqlite:///./aiwenda.db",
    connect_args={"check_same_thread": False},
)

# 创建数据库会话工厂：每次操作数据库前通过它打开一个会话连接
# expire_on_commit=False 让数据在提交并关闭会话后，依然可以直接读取对象属性
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


# 所有 ORM 数据表模型的公共基类
class Base(DeclarativeBase):
    pass


# 生成当前本地时间字符串（格式：年-月-日 时:分:秒），用于记录创建时间
def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# 第 1 张表：用户上传的文档表
class DocumentDB(Base):
    # 指定数据库中的表名
    __tablename__ = "documents"

    # 文档唯一编号（主键，数据库自动递增生成）
    id: Mapped[int] = mapped_column(primary_key=True)

    # 上传时的原始文件名
    filename: Mapped[str] = mapped_column(String(255))

    # 提取后的纯文本正文（Text 类型不限长度，可存放几万字文档）
    content: Mapped[str] = mapped_column(Text)

    # 正文总字数（用于前端列表展示）
    char_count: Mapped[int] = mapped_column(Integer)

    # 上传时间（未显式传值时自动调用 now_str 生成）
    created_at: Mapped[str] = mapped_column(String(30), default=now_str)


# 第 2 张表：聊天会话表（与消息表是一对多关系：1 个会话包含多条消息）
class SessionDB(Base):
    # 指定数据库中的表名
    __tablename__ = "sessions"

    # 会话唯一编号（主键，自动递增）
    id: Mapped[int] = mapped_column(primary_key=True)

    # 会话标题（新建时默认叫“新对话”，支持用户重命名或首问自动命名）
    title: Mapped[str] = mapped_column(String(100), default="新对话")

    # 会话创建时间
    created_at: Mapped[str] = mapped_column(String(30), default=now_str)

    # 一对多关联属性：通过 session.messages 可直接拿到该会话下的全部消息列表
    # cascade="all, delete-orphan" 表示删除某个会话时，自动连带删除它下面的所有消息
    messages: Mapped[list["MessageDB"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
    )


# 第 3 张表：聊天消息表（通过外键 session_id 归属于某一个会话）
class MessageDB(Base):
    # 指定数据库中的表名
    __tablename__ = "messages"

    # 消息唯一编号（主键，自动递增）
    id: Mapped[int] = mapped_column(primary_key=True)

    # 外键字段：指向 sessions 表的 id 列，标明这条消息属于哪个会话
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"))

    # 发言角色："user" 表示用户提问，"assistant" 表示 AI 回答
    role: Mapped[str] = mapped_column(String(20))

    # 消息正文内容（不限长度）
    content: Mapped[str] = mapped_column(Text)

    # 消息发送时间
    created_at: Mapped[str] = mapped_column(String(30), default=now_str)

    # 反向关联属性：通过 message.session 可直接访问这条消息所属的会话对象
    session: Mapped["SessionDB"] = relationship(back_populates="messages")


# 启动时检查数据库：自动创建尚未存在的新表（不会影响已有的 documents 表和数据）
Base.metadata.create_all(bind=engine)
