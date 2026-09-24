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

MAX_CONTEXT_TOKENS =600
enc = tiktoken.get_encoding("cl100k_base")
def estimate_tokens(text):
        return len(enc.encode(str(text)))








@routers.post("/chat", summary="ai聊天")
async def ai_chat_session(request: ChatSessionResponse, session: AsyncSession = Depends(get_session)):
    # 1. 查会话：不存在返回 404 业务码，不再抛 NoResultFound
    res = await session.execute(
        select(AiSession).where(AiSession.session_name == request.session_name)
    )
    ai_session = res.scalars().one_or_none()
    if ai_session is None:
        return Apiresponse(code=404, message="会话不存在", data=None)

    # 2. 会话信息以 DB 里存的为准，请求没传就用库里的
    nick_name = request.nick_name or ai_session.nick_name
    nature = request.nature or ai_session.nature

    # 3. 取历史消息（AiSession 的主键叫 id，不是 session_id！）
    res2 = await session.execute(
        select(AiMessage)
        .where(AiMessage.session_id == ai_session.id)
        .order_by(AiMessage.id)
    )
    ai_message = res2.scalars().all()

    system_prompt = SYSTEM_PROMPT_TEMPLATE%(nick_name,nature)
    base=estimate_tokens(system_prompt)+estimate_tokens(request.message)
    budget =MAX_CONTEXT_TOKENS-base
    picked,used =[],0
    for mes in reversed(ai_message):
        if not mes.content:
            continue
        t=estimate_tokens(mes.content)
        if used +t>budget:
            break
        picked.insert(0,mes)
        used += t
    messages = [{"role": "system", "content": SYSTEM_PROMPT_TEMPLATE % (nick_name, nature)}]
    for mes in picked:
        messages.append({"role": mes.role, "content": mes.content})
    messages.append({"role": "user", "content": request.message})
    logging.info(
        f"上下文：装入 {len(picked)} 条 / {used} token，丢弃 {len(ai_message) - len(picked)} 条，总计约 {base + used},{picked}")

    dropped =ai_message[:len(ai_message)-len(picked)]
    old_upto =ai_session.summary_upto_id or 0
    summary =ai_session.summary or ""

    if dropped:
        new_upto=dropped[-1].id
        if new_upto > old_upto:
            todo =[m for m in dropped if old_upto<m.id]
            try:
                summary = await make_summary(summary,todo)
                ai_session.summary_upto_id =new_upto
                ai_session.summary =summary
            except Exception as e:
                logging.warning(f"生成摘要失败，本轮降级为无摘要：{e}")
                summary = ai_session.summary or ""

        if summary:
            messages.insert(1,{"role": "system", "content": f"以下是你们更早对话的摘要，供你参考：\n{summary}"})

    # 5. 调大模型（同步 SDK 丢到线程池执行，别堵住事件循环）
    if client is None:
        return Apiresponse(code=500, message="未检测到 DEEPSEEK_API_KEY，请在环境变量或 PyCharm 运行配置里设置后重启服务", data=None)

    try:
        response = await asyncio.to_thread(
            client.chat.completions.create,
            model=DEEPSEEK_MODEL,
            messages=messages,
            stream=False,
            # 伴侣闲聊不需要深度思考，关掉更快也更便宜；想要思考就改成 {"type": "enabled"} 并加 reasoning_effort
            extra_body={"thinking": {"type": "disabled"}},
            max_tokens=500,
        )
    except Exception as e:
        logging.error(f"调用大模型失败：{e}")
        return Apiresponse(code=502, message=f"大模型调用失败：{e}", data=None)

    ai_response = response.choices[0].message.content if response.choices else None
    if not ai_response:
        # 思考模式下正文可能为空（只有 reasoning_content），兜一手
        ai_response = "(AI 本次没有返回内容，请再说一句试试)"

    # 6. 落库
    now = datetime.now()
    session.add(AiMessage(session_id=ai_session.id, role="user", content=request.message, create_time=now))
    session.add(AiMessage(session_id=ai_session.id, role="assistant", content=ai_response, create_time=now))
    ai_session.nick_name = nick_name
    ai_session.nature = nature
    try:
        await session.commit()
    except Exception as e:
        logging.error(f"消息落库失败：{e}")
        await session.rollback()
        return Apiresponse(code=500, message=f"消息保存失败：{e}", data=None)

    return Apiresponse(code=200, message="交互成功", data=ai_response)
