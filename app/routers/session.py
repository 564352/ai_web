from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from app.untils import get_session_name
from app.db import get_session,AiSession,AiMessage
from app.schemas import Apiresponse,CreateSessionRequest
routers=APIRouter()

@routers.post("/session",summary="新建会话")
async def create_session(request:CreateSessionRequest,session: AsyncSession = Depends(get_session)):
    session_name = get_session_name()
    session.add(AiSession(session_name=session_name,nick_name=request.nick_name,nature=request.nature,create_time=datetime.now(),update_time=datetime.now()))
    await session.commit()
    return Apiresponse(code=200,message="创建成功",data =session_name)

@routers.get("/session",summary="获取会话列表")
async def get_session_list(session: AsyncSession = Depends(get_session)):
    res =await session.execute(select(AiSession.session_name).order_by(AiSession.session_name))
    session_list=res.scalars().all()
    print(session_list)
    return Apiresponse(code=200,message="获取成功",data=session_list)

@routers.get("/session/{session_name}/messages")
async def get_session_info(session_name: str, session: AsyncSession = Depends(get_session)):
    res =await session.execute(select(AiSession).where(AiSession.session_name==session_name))
    session_info=res.scalars().one_or_none()
    if session_info is None:
        return Apiresponse(code=404,message="会话不存在",data=None)
    res2 = await session.execute(select(AiMessage).where(AiMessage.session_id ==session_info.id))
    ai_message=res2.scalars().all()
    data ={
        "nick_name" : session_info.nick_name,
        "nature" : session_info.nature,
        "session_name" : session_name,
        "messages" : [{"role":msg.role,"content":msg.content}for msg in ai_message]
    }
    return Apiresponse(code=200,message="对话加载成功",data=data)

@routers.delete("/session/{session_name}/messages")
async def delete_session_info(session_name: str, session: AsyncSession = Depends(get_session)):
    res =await session.execute(select(AiSession).where(AiSession.session_name ==session_name))
    ai_session = res.scalars().one_or_none()
    if ai_session is None:
        return Apiresponse(code=404,message="会话不存在",data=None)
    # 先删子表消息，再删会话，避免外键约束导致删除失败
    await session.execute(delete(AiMessage).where(AiMessage.session_id ==ai_session.id))
    await session.execute(delete(AiSession).where(AiSession.session_name==session_name))
    await session.commit()
    return Apiresponse(code=200,message="删除成功",data=session_name)
