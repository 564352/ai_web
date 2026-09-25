from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db import  AiSession


async def get_session_or_none(session_name: str,session: AsyncSession  ):
    res = await session.execute(select(AiSession).where(AiSession.session_name == session_name))
    ai_sessions = res.scalars().one_or_none()
    return ai_sessions