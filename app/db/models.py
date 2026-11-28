from datetime import datetime
from sqlalchemy import Integer, String, DateTime, Text, ForeignKey
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass

class AiMessage(Base):
    __tablename__ = 'ai_message'
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="主键")
    session_id: Mapped[int] = mapped_column(Integer, nullable=False, comment="会话ID")
    role: Mapped[str] = mapped_column(String(20), nullable=False, comment="消息角色：user-用户，assistant-AI")
    content: Mapped[str] = mapped_column(Text, nullable=False, comment="消息内容")
    create_time: Mapped[datetime] = mapped_column(DateTime, nullable=False, comment="创建时间")
    def __str__(self):
        return f"AiMessage(id={self.id}, session_id={self.session_id}, role={self.role}, content={self.content}, create_time={self.create_time})"
class AiPreset(Base):
    """伴侣预设表"""
    __tablename__ = "companion_presets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="主键")
    name: Mapped[str] = mapped_column(String(50), nullable=False, comment="预设名称")
    nick_name: Mapped[str] = mapped_column(String(100), nullable=False, comment="伴侣昵称")
    nature: Mapped[str] = mapped_column(String(500), nullable=False, comment="伴侣性格描述")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, comment="排序顺序")
    create_time: Mapped[datetime] = mapped_column(DateTime, nullable=False, comment="创建时间")

    def __repr__(self):
        return f"AiPreset(id={self.id}, name={self.name}, nick_name={self.nick_name}, nature={self.nature}, sort_order={self.sort_order}, create_time={self.create_time})"


class AiSession(Base):
    """会话表"""
    __tablename__ = "ai_session"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="主键")
    session_name: Mapped[str]= mapped_column(String(50), unique=True, nullable=False, comment="会话名称")
    nick_name: Mapped[str] = mapped_column(String(50), nullable=False, default="小甜甜", comment="伴侣昵称")
    nature: Mapped[str] = mapped_column(String(500), nullable=False, default="活泼开朗的东北姑娘", comment="伴侣性格")
    summary:Mapped[str] = mapped_column(Text,nullable=True,comment ='历史摘要')
    summary_upto_id :Mapped[int] =mapped_column(Integer,nullable=False,default=0,comment='摘要已覆盖到的最后一条消息id')
    create_time: Mapped[datetime] = mapped_column(DateTime, nullable=False, comment="创建时间")
    update_time: Mapped[datetime] = mapped_column(DateTime, nullable=False, comment="更新时间")

    def __repr__(self):
        return f"AiSession(id={self.id}, session_name={self.session_name}, nick_name={self.nick_name}, nature={self.nature}, create_time={self.create_time}, update_time={self.update_time})"

class TokenUsage(Base):
    __tablename__ = "token_usage"
    id :Mapped[int] = mapped_column(Integer,primary_key=True,autoincrement=True,comment="主键")
    session_id:Mapped[int] =mapped_column(Integer,ForeignKey("ai_session.id"),nullable=False,comment="会话ID")
    prompt_tokens:Mapped[int] =mapped_column(Integer,nullable=False,comment="输入消耗")
    completion_tokens:Mapped[int] =mapped_column(Integer,nullable=False,comment="输出消耗")
    total_tokens :Mapped[int] =mapped_column(Integer,nullable=False,comment="总消耗")
    cache_hit_tokens:Mapped[int] =mapped_column(Integer,nullable=False,default=0,comment="缓存命中")
    create_time: Mapped[datetime] = mapped_column(DateTime, nullable=False, comment="创建时间")


    def __repr__(self):
        return f"TokenUsage(id ={self.id},session_id ={self.session_id},prompt_tokens ={self.prompt_tokens},completion_tokens={self.completion_tokens},total_tokens={self.total_tokens},cache_hit_tokens={self.cache_hit_tokens},create_time={self.create_time})"





