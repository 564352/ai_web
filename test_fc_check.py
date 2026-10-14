from app.ai import client, DEEPSEEK_MODEL
from app.tools import TOOLS_SCHEMA

resp =client.chat.completions.create(
    model=DEEPSEEK_MODEL,
    messages=[{"role":"user","content":"现在几点了？"}],
    tools=TOOLS_SCHEMA,
)

msg = resp.choices[0].message
print("content:", msg.content)
print("tool_calls:", msg.tool_calls)