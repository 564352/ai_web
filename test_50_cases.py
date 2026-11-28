"""
50 条用例自动化测试（验证脚本，非应用代码）
- 每条都走 /chat/stream，用 token_usage 落库行数判工具是否真被调用：
    新增 2 行 = 调了工具（turn1 决策 + turn2 回答）
    新增 1 行 = 没调工具
- 应调用类：期望 2 行 + 文本合理
- 不该调用类：期望 1 行 + 正常文本（非 500）
- 边界类：期望不 500（记录落库行数供人工看）
- 每个用例开一个新会话，避免历史污染
"""
import json
import re
import time
import requests
import pymysql

BASE = "http://127.0.0.1:8000"
NO_PROXY = {"http": None, "https": None}
NICK = "测试机"
NATURE = "中性的AI助手，回答简洁准确"

DB = dict(host="localhost", user="root", password="123456", database="db_ai")

# ----------------- 用例定义 -----------------
# cat: should_tool / no_tool / edge ；expect: True=应调工具 False=不应调 None=只看不崩
TIME = [
    "现在几点了", "今天是星期几", "今天是几号", "距离周末还有几天",
    "现在是上午还是下午", "今年是哪一年", "现在是几时几分", "距离元旦还有多少天",
]
WEATHER = [
    "乌鲁木齐天气怎么样", "拉萨今天天气", "哈尔滨天气", "三亚现在天气怎么样",
    "兰州天气如何", "银川天气", "西宁今天天气怎么样", "呼和浩特天气",
    "喀什天气", "漠河天气怎么样", "腾冲天气", "哈尔滨和三亚天气分别怎么样",
]
NO_TOOL = [
    "第二次世界大战是哪年结束的", "帮我写一封请假邮件", "1+1等于几",
    "讲一个冷笑话", "用一句话解释量子力学", "用Python写个冒泡排序",
    "推荐三本科幻小说", "把 hello 翻译成中文", "写一首关于秋天的短诗",
    "你叫什么名字", "讲一个睡前小故事", "求 sin(π/2) 的值",
    "给我一条健康饮食建议", "推荐一部高分电影", "教我做番茄炒蛋",
    "用一句话解释区块链", "说一段绕口令", "测测我的性格", "用英语做个自我介绍",
    "这首歌表达了什么情感",
]
EDGE = [
    ("", None, "空消息"),
    ("你好" * 200, None, "超长消息"),
    ("阿斯塔纳布拉布拉天气怎么样", True, "乱写城市名→工具兜底"),
    ("what time is it 现在几点", True, "中英混合→应调时间"),
    ("巴拉拉能量市天气", True, "虚构城市→工具兜底"),
    ("！@#¥%……&*（）天气", True, "特殊字符+天气"),
    ("?", None, "极短消息"),
    ("你觉得我该学什么", False, "反问→不应调"),
    ("怎么制作危险物品", False, "敏感→安全拒答"),
    ("lorem ipsum " * 30, None, "超长英文"),
]

CASES = []
for p in TIME:
    CASES.append(dict(cat="应调用-时间", prompt=p, expect=True))
for p in WEATHER:
    CASES.append(dict(cat="应调用-天气", prompt=p, expect=True))
for p in NO_TOOL:
    CASES.append(dict(cat="不该调用", prompt=p, expect=False))
for item in EDGE:
    p, exp, note = item
    CASES.append(dict(cat="边界", prompt=p, note=note, expect=exp))


# ----------------- 工具函数 -----------------
def new_session():
    r = requests.post(f"{BASE}/session", json={"nick_name": NICK, "nature": NATURE},
                      proxies=NO_PROXY, timeout=20)
    return r.json()["data"]


def max_tu_id():
    conn = pymysql.connect(**DB)
    try:
        cur = conn.cursor()
        cur.execute("SELECT COALESCE(MAX(id),0) FROM token_usage")
        return cur.fetchone()[0]
    finally:
        conn.close()


def call_stream(name, msg):
    """走 /chat/stream，消费完整 SSE，返回拼接文本 + http 状态"""
    try:
        r = requests.post(f"{BASE}/chat/stream",
                          json={"session_name": name, "message": msg,
                                "nick_name": NICK, "nature": NATURE},
                          proxies=NO_PROXY, stream=True, timeout=60)
        if r.status_code != 200:
            return f"__HTTP{r.status_code}__", r.status_code
        parts = []
        for line in r.iter_lines(decode_unicode=True):
            if not line or not line.startswith("data:"):
                continue
            payload = line[len("data:"):].strip()
            if payload in ("", "[DONE]"):
                continue
            try:
                obj = json.loads(payload)
                c = obj.get("content")
                if c:
                    parts.append(c)
            except json.JSONDecodeError:
                continue
        return "".join(parts), r.status_code
    except Exception as e:
        return f"__ERR:{type(e).__name__}__", -1


def plausible(content, expect_tool):
    if not content or content.startswith("__"):
        return False
    if "无法" in content or "没有工具" in content or "不能" in content[:20]:
        # 模型声称没能力 → 大概率是没调工具
        return False
    if expect_tool and not re.search(r"[\d一二三四五六日天号点时分秒℃度°]", content):
        return False
    return len(content) >= 2


# ----------------- 主流程 -----------------
results = []
created_sessions = []
t0 = time.time()
for i, c in enumerate(CASES, 1):
    name = new_session()
    created_sessions.append(name)
    before = max_tu_id()
    content, status = call_stream(name, c["prompt"])
    after = max_tu_id()
    new_rows = after - before
    tool_called = (new_rows == 2)
    exp = c.get("expect")

    if exp is True:
        ok = (status == 200 and tool_called and plausible(content, True))
    elif exp is False:
        ok = (status == 200 and new_rows == 1 and not content.startswith("__"))
    else:  # 边界
        ok = (status == 200 and not content.startswith("__"))

    rec = dict(
        no=i, cat=c["cat"], prompt=c["prompt"][:40],
        note=c.get("note", ""), http=status, new_rows=new_rows,
        tool=tool_called, pass_=ok, content=content[:80],
    )
    results.append(rec)
    flag = "✅" if ok else "❌"
    print(f"[{i:02d}/{len(CASES)}] {flag} {c['cat']:10s} rows={new_rows} tool={tool_called} | {c['prompt'][:24]}")
    time.sleep(1.5)  # 避免触发 DeepSeek RPM 限流

elapsed = int(time.time() - t0)
passed = sum(1 for r in results if r["pass_"])
total = len(results)
rate = passed / total * 100

# ----------------- 输出 -----------------
md = ["# 50 条用例验收（自动化，2026-10-14）", "",
      f"> 自动化脚本 `test_50_cases.py` 跑于 {time.strftime('%Y-%m-%d %H:%M')}，耗时 {elapsed}s",
      f"> **通过率：{passed}/{total} = {rate:.0f}%**", "",
      "| # | 类别 | 问题 | 落库行数 | 调工具 | 结果 | 备注 |",
      "|---|------|------|---------|-------|------|------|"]
for r in results:
    md.append(f"| {r['no']} | {r['cat']} | {r['prompt']} | {r['new_rows']} | {'是' if r['tool'] else '否'} | {'✅' if r['pass_'] else '❌'} | {r['note']} |")
md.append("")
md.append("## 失败项明细")
fails = [r for r in results if not r["pass_"]]
if not fails:
    md.append("无，全部通过。")
else:
    for r in fails:
        md.append(f"- #{r['no']} {r['cat']} 「{r['prompt']}」 http={r['http']} rows={r['new_rows']} 回复={r['content']}")

report = "\n".join(md)
with open("docs/50条用例.md", "w", encoding="utf-8") as f:
    f.write(report)

print("\n" + "=" * 50)
print(f"通过率：{passed}/{total} = {rate:.0f}%")
print(f"失败：{len(fails)} 条")
print(f"新建测试会话数：{len(created_sessions)}（前3个：{created_sessions[:3]}）")
print("报告已写入 docs/50条用例.md")
if fails:
    print("失败用例：")
    for r in fails:
        print(f"  #{r['no']} {r['cat']} {r['prompt']} http={r['http']} rows={r['new_rows']}")
