import time

import httpx


BASE = "http://127.0.0.1:8000"
NICK ="小甜甜"
NATURE = "活泼开朗的东北姑娘，说话直爽，爱唠嗑"
SCRIPT = [
    "我叫小明，今年25岁，在杭州做后端开发，最喜欢蓝色",   # 1 ← 埋点
    "今天加班到十点，累死了",
    "你猜我晚饭吃的啥",
    "算了不猜了，跟你说个事",
    "对了，我养了只猫叫豆豆，它特别怕打雷",               # 5 ← 埋点
    "昨天打雷它躲沙发底下一天没出来",
    "哈哈是不是很怂",
    "你怕打雷吗",
    "我小时候也怕，后来习惯了",
    "下周五我要去上海出差，你记得提醒我带伞",             # 10 ← 埋点
    "出差大概三天",
    "回来给你带特产",
    "你喜欢吃啥",
    "那我看着买",
    "今天天气不错",
    "周末想去爬山",
    "你陪我去吗",
    "那就这么定了",
    "还有个事，我最近在学AI应用开发",
    "学得还行，就是有点累",
]

#创建会话
r =httpx.post(f"{BASE}/session",json={"nick_name":NICK,"nature":NATURE},timeout=10,trust_env=False)
body=r.json()
if body["code"]!=200:
    raise SystemExit(f"建立会话失败：{body}")
session_name = body["data"]
print("本轮会话：",session_name)
#传数据给ai交互
def send(text, idx):
    t0 = time.time()
    r = httpx.post(f"{BASE}/chat", json={
        "session_name": session_name,
        "message": text,
        "nick_name": NICK,
        "nature": NATURE,
    }, timeout=120)
    cost = time.time() - t0
    body = r.json()
    if body["code"] != 200:
        raise RuntimeError(f"第 {idx} 条失败：{body}")
    reply = body["data"]
    print(f"[{idx:>2}] {cost:5.1f}s | 我：{text[:22]}")
    print(f"       AI：{reply[:60]}")
    return reply
#循环调用与ai对话的方法
for i, text in enumerate(SCRIPT, 1):
    send(text, i)
#验证ai是否能记住埋点
final_q = "考考你记不记得：我叫什么名字？我家猫叫什么？我下周要去哪个城市出差？"
reply = send(final_q, 21)

hits = [k for k in ("小明", "豆豆", "上海") if k in reply]
print("-" * 50)
print(f"命中关键词：{hits}  →  {'✅ 通过' if len(hits) == 3 else '❌ 未通过'}")
