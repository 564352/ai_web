import asyncio
import logging
import json
from collections import defaultdict
from datetime import datetime
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi.responses import StreamingResponse
from app.db import get_session, AiMessage,TokenUsage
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
    session.add(TokenUsage(
        session_id=ai_sessions.id,
        prompt_tokens=response.usage.prompt_tokens,
        completion_tokens=response.usage.completion_tokens,
        total_tokens=response.usage.total_tokens,
        cache_hit_tokens=response.usage.prompt_cache_hit_tokens,
        create_time=date,
    ))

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

    async def event_gen():
        for turn in range(3):
            full = []
            usage = None
            try:
                stream = await asyncio.to_thread(
                client.chat.completions.create,
                model=DEEPSEEK_MODEL,
                messages=messages,
                stream=True,  # ← 唯一和 /chat 的区别
                extra_body={"thinking": {"type": "disabled"}},
                max_tokens=500,
                tools=TOOLS_SCHEMA,
                stream_options={"include_usage": True},
                timeout=30,  # ← SDK 层超时，能真断连
            )
            except Exception as e:
                logging.error(f"调用大模型失败：{e}", exc_info=True)
                return
            calls = defaultdict(lambda: {"id": None, "name": None, "arguments": ""})  # ② 按 index 分组
            while True:
                chunk = await asyncio.to_thread(next, stream, None)  # stream 耗尽时返回 None
                if chunk is None:
                    break
                if chunk.usage is not None:  # ← 必须在 not chunk.choices 之前
                    usage = chunk.usage
                if not chunk.choices:
                    continue
                d = chunk.choices[0].delta
                if d.content:  # 文字：直接打印（event_gen 里换成 yield）
                    yield f"data: {json.dumps({'content': d.content}, ensure_ascii=False)}\n\n"
                    full.append(d.content)
                if d.tool_calls:  # 工具：分片累积
                    for tc in d.tool_calls:
                        b = calls[tc.index]
                        if tc.id:                b["id"] = tc.id
                        if tc.function.name:     b["name"] = tc.function.name
                        if tc.function.arguments: b["arguments"] += tc.function.arguments
            # ④ 这一轮有没有要执行的工具？
            if usage:
                session.add(TokenUsage(
                    session_id=ai_sessions.id,
                    prompt_tokens=usage.prompt_tokens,
                    completion_tokens=usage.completion_tokens,
                    total_tokens=usage.total_tokens,
                    cache_hit_tokens=usage.prompt_cache_hit_tokens,
                    create_time=datetime.now(),
                ))
            tool_calls = [b for b in calls.values() if b["name"]]
            if not tool_calls:
                break
            # ⑤ 有工具 → 把模型这轮决策记进 messages（手工拼成 OpenAI 要的格式），再逐个执行回填
            assistant_tool_calls = [
                {"id": b["id"], "type": "function",
                    "function": {"name": b["name"], "arguments": b["arguments"]}}
                for b in tool_calls
                    ]
            messages.append({
                    "role": "assistant",
                    "content": "".join(full),
                    "tool_calls": assistant_tool_calls,  # 不带这一步，下一轮模型不知道调过工具
            })
            for b in tool_calls:
                fn = TOOL_REGISTRY.get(b["name"])
                try:
                    args = json.loads(b["arguments"] or "{}")
                except json.JSONDecodeError:
                    args = {}
                    logging.info("工具参数JSON解析失败")
                if fn is None:
                    result = f"没有名为 {b['name']} 的工具"
                else:
                    result= await asyncio.to_thread(fn, **args)
                messages.append({
                    "role": "tool", "tool_call_id": b["id"],
                    "name": b["name"], "content": str(result),
                })
                logging.info(f"[工具结果] {b['name']}({args}) -> {result}")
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

