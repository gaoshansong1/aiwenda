"""数据库配置与表模型（SQLite + SQLAlchemy 2.0）"""
from datetime import datetime

from sqlalchemy import Integer, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

# 数据库保存在当前目录的 aiwenda.db 文件里
engine = create_engine(
    "sqlite:///./aiwenda.db",
    connect_args={"check_same_thread": False},
)

SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# 第 1 张表：上传的文档表
class DocumentDB(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    filename: Mapped[str] = mapped_column(String(255))
    # Text 类型不限长度，用来存几万字的文档正文
    content: Mapped[str] = mapped_column(Text)
    char_count: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[str] = mapped_column(String(30), default=now_str)


# 启动时自动创建尚未存在的表
Base.metadata.create_all(bind=engine)
