import logging
from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from app.untils import get_session_name
from app.db import get_session,AiSession,AiMessage
from app.schemas import Apiresponse,CreateSessionRequest
from app.services import get_session_or_none
routers=APIRouter()
#新建会话
@routers.post("/session",summary="新建会话")
async def create_session(request:CreateSessionRequest,session: AsyncSession = Depends(get_session)):
    session_name =get_session_name()
    session.add(AiSession(session_name=session_name,nick_name=request.nick_name,nature=request.nature,create_time=datetime.now(),update_time=datetime.now()))
    await session.commit()
    return Apiresponse(code=200,message="创建成功",data=session_name)
#获取会话列表
@routers.get("/session",summary="获取会话列表")
async def get_session_list(session: AsyncSession = Depends(get_session)):
    #查询全部会话名称
    res =await session.execute(select(AiSession.session_name).order_by(AiSession.session_name.desc()))
    sessions_name = res.scalars().all()
    logging.info(f"获取会话成功{sessions_name}")
    return Apiresponse(code=200,message="获取成功",data=sessions_name)

@routers.get("/session/{session_name}/messages",summary="加载会话信息")
async def get_session_info(session_name: str, session: AsyncSession = Depends(get_session)):
    ai_sessions = await get_session_or_none(session_name=session_name,session=session)
    if ai_sessions is None:
        logging.warning(f"没有获取到{session_name}")
        return Apiresponse(code=404,message="加载失败",data=None)
    res2 = await session.execute(select(AiMessage).where(AiMessage.session_id == ai_sessions.id).order_by(AiMessage.id))
    ai_messages = res2.scalars().all()
    data ={
        "session_name" : session_name,
        "nick_name" : ai_sessions.nick_name,
        "nature" : ai_sessions.nature,
        "messages" : [{"role":m.role,"content":m.content} for m in ai_messages],

    }

    return Apiresponse(code=200,message="加载成功",data=data)

@routers.delete("/session/{session_name}/messages")
async def delete_session_info(session_name: str, session: AsyncSession = Depends(get_session)):
    ai_sessions =await get_session_or_none(session_name,session)
    if ai_sessions is None:
        logging.warning(f"没有获取到{session_name}")
        return Apiresponse(code=404, message="删除失败", data=None)
    res1 = await session.execute(delete(AiMessage).where(AiMessage.session_id == ai_sessions.id))
    await session.execute(delete(AiSession).where(AiSession.session_name == session_name))
    await session.commit()
    logging.info(f"删除会话 {session_name}，连带 {res1.rowcount} 条消息")
    return Apiresponse(code=200,message="删除成功",data=session_name)
