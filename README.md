# AI 伙伴（ai_web）

> 一个记得你喜好和过往对话的 AI 伴侣"更自然

## 一、功能与实测数据

| 功能 | 状态 | 实测数据 |
|---|---|---|
| F1 token 预算 + 摘要缓存 | 已完成 | 21 轮 / 42 条消息 / 1337 token（单条均值 31.8）；阈值 800 时装入 16~17 条约 490 token、最多丢弃 24 条；摘要生成 0 失败；三个跨轮次埋点 100% 命中 |
| 会话 CRUD（4 个接口） | 已完成 | ai_message 外键 ON DELETE CASCADE；孤儿消息 0 |
| 角色预设 | 已完成 | — |
| F2 SSE 流式输出 | 待做 | — |
| F3 Function Calling | 待做 | — |
| F4 工具集 | 待做 | — |
| F8 token 统计 | 待做 | — |

## 二、技术栈

| 层 | 选型 |
|---|---|
| 后端 | FastAPI + SQLAlchemy 2.0（async）+ MySQL |
| 前端 | Vue 3（单文件） |
| 模型 | DeepSeek（deepseek-v4-flash） |
| token 估算 | tiktoken（cl100k_base） |
|   一次对话的链路：`POST /chat`       |   → 查会话 → 拉历史 → token 预算装填 → 摘要注入 → 调 DeepSeek → 双写落库                     |
 

## 三、关键设计决策

1. **用 token 预算，而不是固定条数切片** —— 防止固定的条数会字太多导致token爆炸
2. **从最近往回装填，超预算就 break** —— 让与ai可以了解最近的对话
3. **摘要用 summary_upto_id 做增量更新** —— 用summary_upto_id标记以往压缩到了哪句话
4. **删会话：应用层显式删除 + 数据库 CASCADE 双保险** —— 防止人会忘，新接口容易漏，这样用应用层先删，约束兜底，双保险
5. **同步 SDK 用 asyncio.to_thread 包一层** —— 异步处理防止死锁
6. **双超时：asyncio.wait_for + SDK timeout=30** —— 双超时可以做到双保险，防止前面等待直接报错

## 四、踩过的坑


- **会话不存在时返回 500**	
- 我以为是： 数据库查询出错	
- 实际是：if x is None: 只打了日志没 return，下一行 None.id → AttributeError。​第 2 关和第 3 关各犯一次
- **历史消息顺序"看着对"**
- 我以为是：MySQL 默认按 id 返回	
- 实际是：没有 ORDER BY 时顺序未定义，只是数据少碰巧对了
- **AI 答非所问**	
- 我以为是：模型能力不行	
- 实际是：{"role":..,"content":..} 键名写成 messages——把参数名和列表内字段名搞混了
- **一条空消息让后面历史全丢**
- 我以为是：判断条件写错
- 实际是：空消息该 continue（跳过这条），超预算才 break（到此为止），两个语义混了
- **AI 看到的时间线是倒的**
- 我认为是：insert 位置写错	
- 实际是：倒序遍历必须配 insert(0) 才能还原正序，insert(1) 会堆成乱序
- **摘要一次都生成不了**	
- 我认为是：make_summary 有问题	
- 实际是：try 和 if new_upto > old_upto_id 平级，缓存判断被绕过，todo 未定义 → NameError 被 except 吞掉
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
