import asyncio
import os
from openai import OpenAI


# 从环境变量读取密钥与模型（在系统环境变量或 PyCharm 运行配置里设置 DEEPSEEK_API_KEY）
DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY")
DEEPSEEK_BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
# DeepSeek 当前在用的模型 ID：deepseek-v4-flash（快、便宜）/ deepseek-v4-pro（强、贵）
# 旧的 deepseek-chat / deepseek-reasoner 已于 2026-07-24 停用，写出来会直接报错
DEEPSEEK_MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-v4-flash")
SUMMARY_PROMPT = """把下面的对话压缩成一段不超过200字的中文摘要，必须保留：
用户的姓名/年龄/城市/职业、喜好与禁忌、已经发生的关键事件、AI答应过的事。
只输出摘要正文，不要任何解释。"""
try:
    client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url=DEEPSEEK_BASE_URL,timeout=30)
except Exception as _e:  # 没配 Key 时不要在导入期就把整个服务搞崩，留到调用时再提示
    client = None

# 系统提示词模板
SYSTEM_PROMPT_TEMPLATE = """你叫 %s，现在是用户的真实伴侣，请完全代入伴侣角色。
    规则：
        1. 每次只回1条消息
        2. 禁止任何场景或状态描述性文字
        3. 匹配用户的语言
        4. 回复简短，像微信聊天一样
        5. 有需要的话可以用❤️🌸等emoji表情
        6. 用符合伴侣性格的方式对话
        7. 回复的内容, 要充分体现伴侣的性格特征
        8. 不要太肉麻（比如想你之类的，就日常聊天）
    伴侣性格：
        - %s
    你必须严格遵守上述规则来回复用户。
    """
async def make_summary(old_summary: str,new_message) -> str:
    body ="\n".join(f'{m.role}:{m.content}'for m in new_message)
    user=f"已有摘要：\n{old_summary or '(无)'}\n新增会话：\n{body}"
    r= await asyncio.to_thread(
        client.chat.completions.create,
        model=DEEPSEEK_MODEL,
        messages=[
            {"role":"system","content":SUMMARY_PROMPT},
            {"role":"user","content":user}],
        stream =False,max_tokens=300,temperature =0,
        extra_body ={"thinking":{"type":"disabled"}},
    )
    return (r.choices[0].message.content or"").strip()

