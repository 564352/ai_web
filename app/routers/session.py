import logging
from datetime import datetime

from fastapi import APIRouter, Depends
from fastapi.encoders import jsonable_encoder
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from app.untils import get_session_name
from app.db import get_session,AiSession,AiMessage
from app.schemas import Apiresponse,CreateSessionRequest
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
    json_session = jsonable_encoder(sessions_name)
    return Apiresponse(code=200,message="获取成功",data=json_session)

@routers.get("/session/{session_name}/messages")
async def get_session_info(session_name: str, session: AsyncSession = Depends(get_session)):
    pass

@routers.delete("/session/{session_name}/messages")
async def delete_session_info(session_name: str, session: AsyncSession = Depends(get_session)):
    pass
