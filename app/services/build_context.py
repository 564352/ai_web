import logging
import tiktoken
from sqlalchemy import select
from app.ai import SYSTEM_PROMPT_TEMPLATE, make_summary
from app.db import AiMessage
from app.services.session_services import get_session_or_none


MAX_CONTEXT_TOKENS =2000
enc = tiktoken.get_encoding("cl100k_base")
def estimate_tokens(text):
        return len(enc.encode(str(text)))

async def build_context(request, session):
    ai_sessions = await get_session_or_none(request.session_name, session)
    if ai_sessions is None:
        logging.warning(f"无该会话{request.session_name}")
        return None
    res2 = await session.execute(select(AiMessage).where(AiMessage.session_id == ai_sessions.id).order_by(AiMessage.id))
    ai_messages = res2.scalars().all()
    nick_name = request.nick_name or ai_sessions.nick_name
    nature = request.nature or ai_sessions.nature
    system_prompt = SYSTEM_PROMPT_TEMPLATE % (nick_name, nature)
    base = estimate_tokens(system_prompt) + estimate_tokens(request.message)
    budget = MAX_CONTEXT_TOKENS - base
    picked = []
    used = 0
    for mes in reversed(ai_messages):
        if not mes.content: continue
        t = estimate_tokens(mes.content)
        if used + t > budget:
            break
        picked.insert(0, mes)
        used += t
    logging.info(f"装入 {len(picked)} 条 / {used} token，丢弃 {len(ai_messages) - len(picked)} 条")
    messages = [{"role": "system", "content": system_prompt}]
    for mes in picked:
        messages.append({"role": mes.role, "content": mes.content})
    messages.append({"role": "user", "content": request.message})

    drop_message = ai_messages[:len(ai_messages) - len(picked)]
    old_upto_id = ai_sessions.summary_upto_id or 0
    summary = ai_sessions.summary or ""

    if drop_message:
        new_upto = drop_message[-1].id
        if new_upto > old_upto_id:
            todo = [m for m in drop_message if m.id > old_upto_id]
            try:
                summary = await make_summary(summary, todo)
                ai_sessions.summary = summary
                ai_sessions.summary_upto_id = new_upto
            except Exception as e:
                logging.warning(f"生成摘要失败，本轮降级为无摘要：{e}")
                summary = ai_sessions.summary or ""
        if summary:
            messages.insert(1, {"role": "system", "content": f"以下是你们更早对话的摘要，供你参考：\n{summary}"})
    return ai_sessions,messages,nick_name,nature