# AI 伙伴（ai_web）

> 一个记得你喜好和过往对话的 AI 伴侣

## 一、功能与实测数据

| 功能 | 状态  | 实测数据 |
|---|-----|---|
| F1 token 预算 + 摘要缓存 | 已完成 | 21 轮 / 42 条消息 / 1337 token（单条均值 31.8）；阈值 800 时装入 16~17 条约 490 token、最多丢弃 24 条；摘要生成 0 失败；三个跨轮次埋点 100% 命中 |
| 会话 CRUD（4 个接口） | 已完成 | ai_message 外键 ON DELETE CASCADE；孤儿消息 0 |
| 角色预设 | 已完成 | — |
| F2 SSE 流式输出 | 已完成 | — |
| F3 Function Calling | 已完成 | 闭环跑通：`/chat` + `/chat/stream` 都能调 get_time / weather，多轮工具回填正常 |
| F4 工具集 | 已完成 | get_time + weather（和风，X-QW-Api-Key）；朝阳/多城市边界已覆盖 |
| F8 token 统计 | 已完成 | TokenUsage 表落库；`/chat` 每次 1 行，`/chat/stream` 触发工具时 2 行（一次提问两次 API 调用各记一条）；`cache_hit_tokens` 实测 640→768→896 |
| 50 条用例验收 | 已完成 | 自动化跑 50 条（应调用 / 不该调用 / 边界），功能层面 **50/50 零崩溃**；详见 `docs/50条用例.md` |

## 二、技术栈

| 层 | 选型 |
|---|---|
| 后端 | FastAPI + SQLAlchemy 2.0（async）+ MySQL |
| 前端 | Vue 3（单文件） |
| 模型 | DeepSeek（deepseek-v4-flash） |
| token 估算 | tiktoken（cl100k_base） |

一次对话的链路：`POST /chat` → 查会话 → 拉历史 → token 预算装填 → 摘要注入 → 调 DeepSeek → 双写落库

## 三、关键设计决策

1. **用 token 预算，而不是固定条数切片** —— 因为固定条数无法应对长度不均——10 条长消息可能撑爆上下文，10 条短消息又浪费额度
2. **从最近往回装填，超预算就 break** ——因为预算是总额度而不是"挑短的塞"：最近的一条都塞不下时，更早的更没必要试，所以是 break 不是 continue。
3. **摘要用 summary_upto_id 做增量更新** —— 用summary_upto_id标记以往压缩到了哪句话
4. **删会话：应用层显式删除 + 数据库 CASCADE 双保险** —— 防止人会忘，新接口容易漏，这样用应用层先删，约束兜底，双保险
5. **同步 SDK 用 asyncio.to_thread 包一层** ——  OpenAI SDK 是同步阻塞的，直接在 async def 里调用会卡死整个事件循环，导致其他请求全部排队（实测出现过 15 秒延迟）。丢到线程池才能让事件循环继续处理别的请求。
6. **双超时：asyncio.wait_for + SDK timeout=30** ——  因为 wait_for 只取消协程等待，杀不掉线程池里已经提交的任务（僵尸线程会耗尽默认线程池）；真正断开 HTTP 连接要靠 SDK 的 timeout= 参数。两个都要有。

## 四、踩过的坑


- **会话不存在时返回 500**	
  - 我以为是： 数据库查询出错	
  - 实际是：if x is None: 只打了日志没 return，下一行 None.id → AttributeError。第 2 关和第 3 关各犯一次
- **历史消息顺序"看着对"**
  - 我以为是：MySQL 默认按 id 返回	
  - 实际是：没有 ORDER BY 时顺序未定义，只是数据少碰巧对了
- **AI 答非所问**	
  - 我以为是：模型能力不行	
  - 实际是：{"role":..,"content":..} 键名写成 messages——把参数名和列表内字段名搞混了
- **前几轮接口直接报错**	
  - 我认为是：模型调用参数错	
  - 实际是：整段调用被缩进进了 if drop_message:，没消息可丢时根本不执行，函数返回 None
- **rowcount 永远是 1**	
  - 我认为是：只删了一条	
  - 实际是：取的是 delete(AiSession) 的结果，应该取 delete(AiMessage) 的
- **21 轮测试全绿	**	
  - 我认为是：代码没问题
  - 实际是：脚本每轮都传 nick_name，永远触发不到 None 分支——"提示词直接用 request 值"这个 bug 测不出来
- **21 轮测试通过，以为摘要能用**	
  - 我认为是：摘要生效了	
  - 实际是：42 条消息才 1337 token，装得下，丢弃 K 恒为 0。要 27 轮才触发摘要


## 五、本地运行

1. `uv sync`
2. 根目录 `date.env` 配 `DB_USER` / `DB_PASS` / `DB_HOST` / `DB_PORT` / `DB_NAME`
3. 系统环境变量配 `DEEPSEEK_API_KEY`
4. `python main.py`
5. 接口文档见 `docs/接口文档.md`
