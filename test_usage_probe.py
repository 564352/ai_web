import os
import httpx
from openai import OpenAI

client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com",
    http_client=httpx.Client(trust_env=False),
)
MODEL = "deepseek-v4-flash"
messages = [{"role": "user", "content": "用一句话介绍北京"}]

print("=== 1) 非流式 usage ===")
r = client.chat.completions.create(model=MODEL, messages=messages, stream=False)
print("type:", type(r.usage))
print("fields:", r.usage.model_dump() if hasattr(r.usage, "model_dump") else r.usage)

print("\n=== 2) 流式 + stream_options include_usage ===")
stream = client.chat.completions.create(
    model=MODEL, messages=messages, stream=True,
    stream_options={"include_usage": True},
)
usage_chunk = None
for chunk in stream:
    if chunk.usage is not None:
        usage_chunk = chunk.usage
print("最后一个 chunk 的 usage:",
      usage_chunk.model_dump() if usage_chunk and hasattr(usage_chunk, "model_dump") else usage_chunk)

print("\n=== 3) 流式 不带 include_usage（对照） ===")
stream = client.chat.completions.create(model=MODEL, messages=messages, stream=True)
has_any = False
for chunk in stream:
    if chunk.usage is not None:
        has_any = True
        break
print("不带 include_usage 时，任何 chunk 有 usage 吗？", has_any)
