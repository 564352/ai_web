import asyncio
import logging
import json
from datetime import datetime
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi.responses import StreamingResponse
from app.db import get_session, AiMessage
from app.schemas import ChatSessionResponse, Apiresponse
from app.ai import  client, DEEPSEEK_MODEL
from app.services import build_context
from app.tools import TOOL_REGISTRY,TOOLS_SCHEMA
routers = APIRouter()




@routers.post("/chat", summary="ai聊天")
async def ai_chat_session(request: ChatSessionResponse, session: AsyncSession = Depends(get_session)):
    res = await build_context(request, session)
    if res is None:
        return Apiresponse( code=404, message="会话不存在", data=None)
    ai_sessions,messages,nick_name,nature = res

    if client is  None:
        logging.error("未检测到 DEEPSEEK_API_KEY，请在环境变量或 PyCharm 运行配置里设置后重启服务")
        return Apiresponse(code=500,message="未检测到 DEEPSEEK_API_KEY，请在环境变量或 PyCharm 运行配置里设置后重启服务",data=None)
    # 调大模型（同步 SDK 丢到线程池执行，别堵住事件循环）
    ai_response = None
    try:

        for _ in range(3):
            response = await asyncio.wait_for(
                asyncio.to_thread(
                client.chat.completions.create,
                model=DEEPSEEK_MODEL,
                messages=messages,
                stream=False,
                extra_body={"thinking": {"type": "disabled"}},
                max_tokens=500,
                tools = TOOLS_SCHEMA,
            ),
            timeout=30  # 30秒超时
        )
            msg = response.choices[0].message
            if not msg.tool_calls:
                ai_response = msg.content
                break
            messages.append({"role":"assistant","content":msg.content or "","tool_calls":msg.tool_calls})
            for tc in msg.tool_calls:
                fn = TOOL_REGISTRY.get(tc.function.name)  # ① 名字 → 真函数
                args = json.loads(tc.function.arguments or "{}")  # ② 字符串 → 字典

                if fn is None:  # ③ 防模型瞎编名字
                    result = f"没有名为 {tc.function.name} 的工具"
                else:
                    try:
                        result = await asyncio.to_thread(fn, **args) # 执行
                    except Exception as e:
                        logging.error(f"工具 {tc.function.name} 执行失败：{type(e).__name__}: {e}", exc_info=True)
                        result = f"工具执行失败：{e}"  # 出错也别崩

                messages.append({  # ④ 每个 tc 回填一条
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "name": tc.function.name,
                    "content": str(result),  # 保证是字符串
                })
    except asyncio.TimeoutError:
        logging.error("大模型调用超时")
        return Apiresponse(code=502, message="大模型调用超时", data=None)
    except Exception as e:
        logging.error(f"调用大模型失败：{e}", exc_info=True)
        return Apiresponse(code=502, message=f"大模型调用失败：{e}", data=None)
    if not ai_response:
        ai_response = "(AI 本次没有返回内容，请再说一句试试)"
    date = datetime.now()
    session.add(AiMessage(session_id=ai_sessions.id, role="user", content=request.message, create_time=date))
    session.add(AiMessage(session_id=ai_sessions.id, role="assistant", content=ai_response, create_time=date))
    ai_sessions.nick_name =nick_name
    ai_sessions.nature =nature
    try:
        await session.commit()
    except Exception as e:
        logging.error(f"消息落库失败：{e}")
        await session.rollback()
        return Apiresponse(code=500, message=f"消息保存失败：{e}", data=None)
    return Apiresponse(code=200,message="交互成功",data=ai_response)


@routers.post("/chat/stream", summary="ai聊天-流式")
async def ai_session_stream(request: ChatSessionResponse, session: AsyncSession = Depends(get_session)):
    res = await build_context(request, session)
    if res is None:
        return Apiresponse( code=404, message="会话不存在", data=None)
    ai_sessions,messages,nick_name,nature = res
    if client is  None:
        logging.error("未检测到 DEEPSEEK_API_KEY，请在环境变量或 PyCharm 运行配置里设置后重启服务")
        return Apiresponse(code=500,message="未检测到 DEEPSEEK_API_KEY，请在环境变量或 PyCharm 运行配置里设置后重启服务",data=None)
    try:
        stream = await asyncio.to_thread(
            client.chat.completions.create,
            model=DEEPSEEK_MODEL,
            messages=messages,
            stream=True,  # ← 唯一和 /chat 的区别
            extra_body={"thinking": {"type": "disabled"}},
            max_tokens=500,
            timeout=30,  # ← SDK 层超时，能真断连
        )
    except Exception as e:
        logging.error(f"调用大模型失败：{e}", exc_info=True)
        return Apiresponse(code=502, message="AI 暂时没响应，请稍后再试", data=None)

    async def event_gen():
        full = []
        while True:
            chunk = await asyncio.to_thread(next, stream, None)  # stream 耗尽时返回 None
            if chunk is None:
                break
            delta = chunk.choices[0].delta.content if chunk.choices else None
            if not delta:  # 结束前的空 delta 必须跳过，否则拼出 "None"
                    continue
            full.append(delta)
            yield f"data: {json.dumps({'content': delta}, ensure_ascii=False)}\n\n"
        logging.info(f"流式结束，共 {len(full)} 块 / {len(''.join(full))} 字")
        ai_response = "".join(full)
        if not ai_response:
            ai_response = "(AI 本次没有返回内容，请再说一句试试)"
        date = datetime.now()
        session.add(AiMessage(session_id=ai_sessions.id, role="user", content=request.message, create_time=date))
        session.add(AiMessage(session_id=ai_sessions.id, role="assistant", content=ai_response, create_time=date))
        ai_sessions.nick_name = nick_name
        ai_sessions.nature = nature
        try:
            await session.commit()
        except Exception as e:
            logging.error(f"消息落库失败：{e}")
            await session.rollback()
    return StreamingResponse(event_gen(),media_type="text/event-stream",headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},)

