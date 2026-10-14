"""探测：流式响应里 tool_calls 的增量结构（跑完可删）"""
from app.ai import client, DEEPSEEK_MODEL
from app.tools import TOOLS_SCHEMA

stream = client.chat.completions.create(
    model=DEEPSEEK_MODEL,
    messages=[{"role": "user", "content": "北京天气怎么样"}],
    tools=TOOLS_SCHEMA,
    stream=True,
    extra_body={"thinking": {"type": "disabled"}},
)

for i, chunk in enumerate(stream):
    d = chunk.choices[0].delta
    print(f"[{i}] content={d.content!r} tool_calls={d.tool_calls} finish={chunk.choices[0].finish_reason!r}")
