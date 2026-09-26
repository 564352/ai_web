import asyncio
import logging
from datetime import datetime

import tiktoken
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session, AiSession, AiMessage
from app.schemas import ChatSessionResponse, Apiresponse
from app.ai import SYSTEM_PROMPT_TEMPLATE, client, DEEPSEEK_MODEL,make_summary

routers = APIRouter()

MAX_CONTEXT_TOKENS =2000
enc = tiktoken.get_encoding("cl100k_base")
def estimate_tokens(text):
        return len(enc.encode(str(text)))








@routers.post("/chat", summary="ai聊天")
async def ai_chat_session(request: ChatSessionResponse, session: AsyncSession = Depends(get_session)):
    res =await session.execute(select(AiSession).where(AiSession.session_name == request.session_name))
    ai_sessions = res.scalars().one_or_none()
    if  ai_sessions is None:
        logging.warning(f"无该会话{request.session_name}")
        return Apiresponse(code=404,message="会话获取失败",data=None)
    res2 =await session.execute(select(AiMessage).where(AiMessage.session_id == ai_sessions.id).order_by(AiMessage.id))
    ai_messages = res2.scalars().all()
    nick_name =  request.nick_name or ai_sessions.nick_name
    nature = request.nature or ai_sessions.nature
    system_prompt = SYSTEM_PROMPT_TEMPLATE%(nick_name,nature)
    base = estimate_tokens(system_prompt)+estimate_tokens(request.message)
    budget =MAX_CONTEXT_TOKENS -base
    picked =[]
    used =0
    for mes in reversed(ai_messages):
        if not mes.content : continue
        t = estimate_tokens(mes.content)
        if used+t > budget:
            break
        picked.insert(0,mes)
        used += t
    logging.info(f"装入 {len(picked)} 条 / {used} token，丢弃 {len(ai_messages) - len(picked)} 条")
    messages = [{"role":"system","content":system_prompt}]
    for mes in picked:
        messages.append({"role":mes.role,"content":mes.content})
    messages.append({"role":"user","content":request.message})

    drop_message =ai_messages[:len(ai_messages)-len(picked)]
    old_upto_id = ai_sessions.summary_upto_id or 0
    summary = ai_sessions.summary or ""

    if drop_message:
        new_upto = drop_message[-1].id
        if new_upto>old_upto_id:
            todo= [m for m in drop_message if m.id>old_upto_id]
            try:
                summary = await make_summary(summary,todo)
                ai_sessions.summary = summary
                ai_sessions.summary_upto_id = new_upto
            except Exception as e:
                logging.warning(f"生成摘要失败，本轮降级为无摘要：{e}")
                summary = ai_sessions.summary or ""
        if summary:
            messages.insert(1, {"role": "system", "content": f"以下是你们更早对话的摘要，供你参考：\n{summary}"})

    if client is  None:
        logging.error("未检测到 DEEPSEEK_API_KEY，请在环境变量或 PyCharm 运行配置里设置后重启服务")
        return Apiresponse(code=500,message="未检测到 DEEPSEEK_API_KEY，请在环境变量或 PyCharm 运行配置里设置后重启服务",data=None)
    # 调大模型（同步 SDK 丢到线程池执行，别堵住事件循环）
    try:
        response = await asyncio.wait_for(
            asyncio.to_thread(
                client.chat.completions.create,
                model=DEEPSEEK_MODEL,
                messages=messages,
                stream=False,
                extra_body={"thinking": {"type": "disabled"}},
                max_tokens=500,
            ),
            timeout=30  # 30秒超时
        )
    except asyncio.TimeoutError:
        logging.error("大模型调用超时")
        return Apiresponse(code=502, message="大模型调用超时", data=None)
    except Exception as e:
        logging.error(f"调用大模型失败：{e}", exc_info=True)
        return Apiresponse(code=502, message=f"大模型调用失败：{e}", data=None)
    ai_response =response.choices[0].message.content if response.choices else None
    if not ai_response:
        ai_response ="(AI 本次没有返回内容，请再说一句试试)"
    date =datetime.now()
    session.add(AiMessage(session_id=ai_sessions.id,role ="user",content=request.message,create_time=date))
    session.add(AiMessage(session_id=ai_sessions.id,role ="assistant",content=ai_response,create_time=date))
    ai_sessions.nick_name =nick_name
    ai_sessions.nature =nature
    try:
        await session.commit()
    except Exception as e:
        logging.error(f"消息落库失败：{e}")
        await session.rollback()
        return Apiresponse(code=500, message=f"消息保存失败：{e}", data=None)
    return Apiresponse(code=200,message="交互成功",data=ai_response)
